"""Import en BROUILLON des règles périodiques que la matrice V2 retient (proposition NON validée par un juriste).

Garde-fous prouvés ici : seul le statut brouillon est possible, une règle déjà présente (validée ou non) n'est jamais touchée,
le moteur ne produit aucune date à partir d'un brouillon, les règles que la V2 corrige ou suspend ne sont pas importées.
"""
import io
import json
import tempfile
import unittest.mock as mock
from copy import deepcopy
from datetime import date
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError, OperationalError
from django.test import TestCase

from audit.models import Action, AuditEvent
from md_conformite import matrice_brouillons as mb
from md_conformite.models import PERIODICITE_MAXIMALE_EN_MOIS, RegleConformite
from md_conformite.moteur import Etat, evaluer

AUJOURD_HUI = date(2026, 11, 26)


def donnees():
    return mb.lire_donnees()


def une_regle(**changements):
    base = {"code": "regle-essai", "profil": "profil-essai", "intitule": "Obligation d'essai", "periodicite_mois": 12,
            "depart_v1": "dernière réalisation", "source_citee_v1": "Article cité", "verification_v1": "O", "reserve_v1": "Réserve",
            "decision_v2": "À RETENIR APRÈS VALIDATION", "correction_v2": "Correction", "controles_v2": "Contrôles"}
    return {**base, **changements}


def enveloppe(*regles, ecartees=()):
    return {"avertissement": "Proposition non validée juridiquement.", "regles": list(regles), "ecartees": list(ecartees)}


class DonneesTests(TestCase):
    def test_the_file_holds_the_seventeen_rules_the_v2_retains_and_the_thirteen_it_sets_aside(self):
        d = donnees()
        self.assertEqual(len(d["regles"]), 17)
        self.assertEqual(len(d["ecartees"]), 13)
        self.assertEqual(len({r["code"] for r in d["regles"]}), 17, "codes uniques")
        self.assertFalse({r["code"] for r in d["regles"]} & {e["code"] for e in d["ecartees"]})

    def test_the_file_states_that_it_is_not_validated(self):
        self.assertIn("non validée", donnees()["avertissement"].lower())

    def test_every_retained_rule_is_complete_and_within_the_limits_of_the_model(self):
        for r in donnees()["regles"]:
            with self.subTest(code=r["code"]):
                self.assertTrue(r["source_citee_v1"].strip())
                self.assertIn(r["verification_v1"][0], "POS")
                self.assertTrue(r["decision_v2"].startswith("À RETENIR"))
                self.assertGreaterEqual(r["periodicite_mois"], 1)
                self.assertLessEqual(r["periodicite_mois"], PERIODICITE_MAXIMALE_EN_MOIS)
                self.assertLessEqual(len(r["intitule"]), 200)
                self.assertLessEqual(len(r["profil"]), 100)
                self.assertLessEqual(len(r["code"]), 60)

    def test_a_rule_the_v2_corrects_or_suspends_is_not_in_the_import_list(self):
        for r in donnees()["regles"]:
            self.assertFalse(r["decision_v2"].startswith(("À CORRIGER", "À SUSPENDRE", "À CONFIRMER", "À CLASSER")), r["code"])


class ImportTests(TestCase):
    def test_every_rule_is_created_as_a_draft_with_nothing_that_could_pass_for_a_validation(self):
        resultat = mb.importer_brouillons(donnees())
        self.assertEqual((len(resultat.creees), len(resultat.deja_presentes)), (17, 0))
        self.assertEqual(RegleConformite.objects.count(), 17)
        for regle in RegleConformite.objects.all():
            with self.subTest(code=regle.code):
                self.assertEqual(regle.statut, RegleConformite.BROUILLON)
                self.assertFalse(regle.fictive)
                self.assertEqual(regle.version, 1)
                self.assertEqual(regle.reference_validation, "")
                self.assertIsNone(regle.date_validation)
                self.assertIsNone(regle.valide_du)
                self.assertIsNone(regle.date_consultation)

    def test_the_source_keeps_the_citation_the_verification_level_and_the_v2_reservations(self):
        mb.importer_brouillons(donnees())
        regle = RegleConformite.objects.get(code="hoguet-carte-renouvellement")
        self.assertIn("NON VALIDÉ", regle.source)
        self.assertIn("Décret 72-678, art. 80", regle.source)
        self.assertIn("Niveau de vérification V1 : P", regle.source)
        self.assertIn("À RETENIR APRÈS VALIDATION", regle.source)
        self.assertIn("Correction V2", regle.source)

    def test_a_second_run_creates_nothing_more(self):
        mb.importer_brouillons(donnees())
        resultat = mb.importer_brouillons(donnees())
        self.assertEqual((len(resultat.creees), len(resultat.deja_presentes)), (0, 17))
        self.assertEqual(RegleConformite.objects.count(), 17)

    def test_a_rule_already_validated_is_never_touched(self):
        validee = RegleConformite.objects.create(
            code="hoguet-carte-renouvellement", version=1, profil="cabinet-carte-hoguet", intitule="Autre intitulé", periodicite_mois=24,
            source="Source lue par le juriste", date_consultation=date(2026, 1, 1), reference_validation="DOC-1",
            date_validation=date(2026, 2, 1), valide_du=date(2026, 1, 1), statut=RegleConformite.VALIDEE)
        resultat = mb.importer_brouillons(donnees())
        validee.refresh_from_db()
        self.assertEqual(validee.source, "Source lue par le juriste")
        self.assertEqual(validee.periodicite_mois, 24)
        self.assertEqual(validee.statut, RegleConformite.VALIDEE)
        self.assertIn(("hoguet-carte-renouvellement", "cabinet-carte-hoguet"), resultat.deja_presentes)
        self.assertEqual(len(resultat.creees), 16)

    def test_an_existing_draft_edited_by_hand_is_not_overwritten(self):
        mb.importer_brouillons(donnees())
        regle = RegleConformite.objects.get(code="copro-ramonage")
        regle.source = "Texte relu par le juriste"
        regle.save()
        mb.importer_brouillons(donnees())
        regle.refresh_from_db()
        self.assertEqual(regle.source, "Texte relu par le juriste")

    def test_the_rules_the_v2_sets_aside_are_not_created(self):
        mb.importer_brouillons(donnees())
        ecartees = {e["code"] for e in donnees()["ecartees"]}
        self.assertFalse(RegleConformite.objects.filter(code__in=ecartees).exists())

    def test_each_creation_leaves_an_audit_trace_without_the_source(self):
        mb.importer_brouillons(donnees())
        evenements = AuditEvent.objects.filter(action=Action.REGLE_CONFORMITE)
        self.assertEqual(evenements.count(), 17)
        for e in evenements:
            self.assertEqual(e.details["operation"], "creee")
            self.assertNotIn("source", e.details)
            self.assertNotIn("Décret", str(e.details))          # ni la citation ni aucun texte de la source
            self.assertNotIn("NON VALIDÉ", str(e.details))


class MoteurTests(TestCase):
    def test_the_engine_never_computes_a_date_from_an_imported_draft(self):
        mb.importer_brouillons(donnees())
        self.assertEqual(RegleConformite.objects.count(), 17, "sans brouillon importé, la boucle ci-dessous ne prouverait rien")
        for regle in RegleConformite.objects.all():
            with self.subTest(code=regle.code):
                evaluation = evaluer(regle.code, regle.profil, date(2026, 1, 1), AUJOURD_HUI)
                self.assertEqual(evaluation.etat, Etat.INDETERMINE)
                self.assertTrue(any("validée" in m for m in evaluation.motifs), evaluation.motifs)

    def test_a_draft_cannot_be_validated_without_the_lawyers_evidence(self):
        mb.importer_brouillons(donnees())
        regle = RegleConformite.objects.get(code="copro-ramonage")
        regle.statut = RegleConformite.VALIDEE
        with self.assertRaises(ValidationError) as erreur:
            regle.full_clean()
        message = " ".join(erreur.exception.messages)
        for manque in ("la référence de validation", "la date de consultation", "la date de validation", "le début de la période de vigueur"):
            self.assertIn(manque, message)


class DonneesInvalidesTests(TestCase):
    def refuse(self, contenu, morceau):
        with self.assertRaises(ValueError) as erreur:
            mb.importer_brouillons(contenu)
        self.assertIn(morceau, str(erreur.exception))
        self.assertEqual(RegleConformite.objects.count(), 0, "rien n'est écrit quand les données sont refusées")

    def test_a_rule_whose_decision_is_not_retained_is_refused(self):
        self.refuse(enveloppe(une_regle(decision_v2="À CORRIGER — ANCRE INCORRECTE")), "décision")

    def test_a_missing_field_is_refused(self):
        regle = une_regle()
        del regle["source_citee_v1"]
        self.refuse(enveloppe(regle), "source_citee_v1")

    def test_an_empty_citation_is_refused(self):
        self.refuse(enveloppe(une_regle(source_citee_v1="  ")), "source")

    def test_a_period_outside_the_limits_is_refused(self):
        self.refuse(enveloppe(une_regle(periodicite_mois=0)), "périodicité")
        self.refuse(enveloppe(une_regle(periodicite_mois=PERIODICITE_MAXIMALE_EN_MOIS + 1)), "périodicité")

    def test_a_duplicate_code_is_refused(self):
        self.refuse(enveloppe(une_regle(), une_regle()), "doublon")

    def test_an_unknown_verification_level_is_refused(self):
        self.refuse(enveloppe(une_regle(verification_v1="Z")), "vérification")

    def test_a_file_that_claims_a_status_is_refused(self):
        self.refuse(enveloppe(une_regle(statut="validee")), "statut")

    def test_a_file_without_the_non_validated_warning_is_refused(self):
        contenu = enveloppe(une_regle())
        contenu["avertissement"] = "Règles officielles."
        self.refuse(contenu, "avertissement")

    def test_a_mistake_in_one_rule_writes_none_of_the_valid_ones(self):
        self.refuse(enveloppe(une_regle(code="bonne-regle"), une_regle(code="mauvaise", periodicite_mois=0)), "périodicité")


class LectureTests(TestCase):
    def ecrire(self, contenu):
        dossier = tempfile.TemporaryDirectory()
        self.addCleanup(dossier.cleanup)
        chemin = Path(dossier.name) / "matrice.json"
        chemin.write_text(contenu if isinstance(contenu, str) else json.dumps(contenu), encoding="utf-8")
        return chemin

    def test_a_missing_file_is_a_clear_error(self):
        with self.assertRaises(ValueError) as erreur:
            mb.lire_donnees(Path(tempfile.gettempdir()) / "absent-matrice.json")
        self.assertIn("introuvable", str(erreur.exception))

    def test_a_file_that_is_not_json_is_a_clear_error(self):
        with self.assertRaises(ValueError) as erreur:
            mb.lire_donnees(self.ecrire("{pas du json"))
        self.assertIn("JSON", str(erreur.exception))

    def test_a_file_that_is_not_an_object_is_a_clear_error(self):
        with self.assertRaises(ValueError) as erreur:
            mb.lire_donnees(self.ecrire("[1, 2]"))
        self.assertIn("objet JSON", str(erreur.exception))

    def test_a_directory_instead_of_a_file_is_a_clear_error(self):
        with self.assertRaises(ValueError) as erreur:
            mb.lire_donnees(Path(tempfile.gettempdir()))
        self.assertIn("illisible", str(erreur.exception))
        self.assertNotIn(tempfile.gettempdir(), str(erreur.exception), "aucun chemin dans le message")


class CommandeTests(TestCase):
    def lancer(self, *args):
        sortie = io.StringIO()
        call_command("charger_matrice_brouillons", *args, stdout=sortie)
        return sortie.getvalue()

    def test_the_command_creates_the_drafts_and_reports_the_counts(self):
        texte = self.lancer()
        self.assertIn("17 brouillon(s) créé(s)", texte)
        self.assertEqual(RegleConformite.objects.exclude(statut=RegleConformite.BROUILLON).count(), 0)

    def test_the_command_says_nothing_is_active_until_a_lawyer_validates(self):
        self.assertIn("aucune règle n'est activée", self.lancer().lower())

    def test_a_dry_run_writes_nothing(self):
        texte = self.lancer("--a-blanc")
        self.assertIn("17 brouillon(s) seraient créé(s)", texte)
        self.assertEqual(RegleConformite.objects.count(), 0)

    def test_a_second_run_reports_the_rules_already_present(self):
        self.lancer()
        self.assertIn("0 brouillon(s) créé(s), 17 déjà présente(s)", self.lancer())

    def test_an_unreadable_file_is_a_command_error_not_a_traceback(self):
        with self.assertRaises(CommandError):
            self.lancer("--fichier", str(Path(tempfile.gettempdir()) / "absent-matrice.json"))
        self.assertEqual(RegleConformite.objects.count(), 0)

    def test_an_invalid_file_is_a_command_error_and_writes_nothing(self):
        contenu = deepcopy(enveloppe(une_regle(periodicite_mois=0)))
        dossier = tempfile.TemporaryDirectory()
        self.addCleanup(dossier.cleanup)
        chemin = Path(dossier.name) / "matrice.json"
        chemin.write_text(json.dumps(contenu), encoding="utf-8")
        with self.assertRaises(CommandError):
            self.lancer("--fichier", str(chemin))
        self.assertEqual(RegleConformite.objects.count(), 0)


PANNE = "disque plein /var/interne/secret-disque"


class PannesDEcritureTests(TestCase):
    """Une panne de la base en cours d'import n'écrit rien à moitié, n'expose aucun détail interne et se dit clairement."""

    def lancer(self, *args):
        sortie = io.StringIO()
        call_command("charger_matrice_brouillons", *args, stdout=sortie)
        return sortie.getvalue()

    def panne_a_la_quatrieme_ecriture(self, erreur):
        reelle = RegleConformite.save
        appels = []

        def save(regle, *args, **kwargs):
            appels.append(regle.code)
            if len(appels) == 4:
                raise erreur
            return reelle(regle, *args, **kwargs)

        return mock.patch.object(RegleConformite, "save", save)

    def test_a_database_failure_midway_writes_nothing_at_all(self):
        with self.panne_a_la_quatrieme_ecriture(OperationalError(PANNE)), self.assertRaises(CommandError):
            self.lancer()
        self.assertEqual(RegleConformite.objects.count(), 0)

    def test_a_violated_constraint_midway_writes_nothing_at_all(self):
        with self.panne_a_la_quatrieme_ecriture(IntegrityError(PANNE)), self.assertRaises(CommandError):
            self.lancer()
        self.assertEqual(RegleConformite.objects.count(), 0)

    def test_the_message_is_clear_and_never_repeats_the_internal_detail(self):
        with self.panne_a_la_quatrieme_ecriture(OperationalError(PANNE)), self.assertRaises(CommandError) as erreur:
            self.lancer()
        message = str(erreur.exception)
        self.assertIn("rien n'a été écrit", message)
        self.assertNotIn("secret-disque", message)
        self.assertNotIn("Traceback", message)

    def test_the_failure_is_logged_for_the_administrator_with_its_detail(self):
        with self.panne_a_la_quatrieme_ecriture(OperationalError(PANNE)), self.assertLogs("md_conformite", level="ERROR") as journal, \
                self.assertRaises(CommandError):
            self.lancer()
        self.assertIn("secret-disque", "\n".join(journal.output))

    def test_the_import_can_be_run_again_after_a_failure_and_then_succeeds(self):
        with self.panne_a_la_quatrieme_ecriture(OperationalError(PANNE)), self.assertRaises(CommandError):
            self.lancer()
        self.assertIn("17 brouillon(s) créé(s)", self.lancer())

    def test_a_failure_during_a_dry_run_is_impossible_because_nothing_is_written(self):
        with self.panne_a_la_quatrieme_ecriture(OperationalError(PANNE)):
            self.assertIn("17 brouillon(s) seraient créé(s)", self.lancer("--a-blanc"))
        self.assertEqual(RegleConformite.objects.count(), 0)

    def test_a_failure_while_looking_up_existing_rules_is_also_a_clear_error(self):
        with mock.patch("md_conformite.matrice_brouillons.RegleConformite.objects") as gestionnaire:
            gestionnaire.filter.side_effect = OperationalError(PANNE)
            with self.assertRaises(CommandError) as erreur:
                self.lancer()
        self.assertNotIn("secret-disque", str(erreur.exception))
        self.assertIn("rien n'a été écrit", str(erreur.exception))
