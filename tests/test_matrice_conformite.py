"""P5.4 (structure seulement) : la matrice réglementaire versionnée et le moteur fail-closed.

CE FICHIER ET CE CODE NE CONTIENNENT AUCUNE RÈGLE LÉGALE. Les règles réelles viendront d'une matrice écrite, sourcée et validée par un
juriste (REQ-DEC-05 et 20). Tous les jeux de données ci-dessous sont FICTIFS : intitulés marqués « [FICTIF] », source « FICTIVE »,
aucune valeur juridique, et ils ne servent qu'à prouver le comportement du moteur.

Principes testés : une règle n'est utilisable que si elle est validée, complète, sourcée, en vigueur et sans ambiguïté ; sinon le moteur
répond « indéterminé » et dit pourquoi (fail-closed) ; il ne répond JAMAIS « conforme » ; une règle validée ne se modifie pas (on crée une
nouvelle version) ; une règle fictive est refusée hors des tests ; aucune règle n'est livrée avec le code.
"""
import dataclasses
import datetime
import re
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.contrib.admin.sites import site as admin_site
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.test import TestCase, override_settings, skipUnlessDBFeature
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from md_conformite.models import MARQUE_FICTIVE, RegleConformite
from md_conformite.moteur import Etat, Evaluation, evaluer

D = datetime.date
AUJOURD_HUI = D(2026, 6, 15)
ROOT = Path(__file__).resolve().parent.parent
CODE, PROFIL = "regle-fictive-a", "profil-fictif"
SOURCE_FICTIVE = "SOURCE FICTIVE : exemple de test, aucune valeur juridique"
VALIDATION_FICTIVE = "VALIDATION FICTIVE DE TEST"


def regle(**overrides):
    """Une règle validée, complète et FICTIVE (marquée comme telle) ; les surcharges permettent chaque cas limite."""
    valeurs = {
        "code": CODE, "version": 1, "profil": PROFIL, "intitule": f"{MARQUE_FICTIVE} Règle de test", "fictive": True,
        "periodicite_mois": 12, "source": SOURCE_FICTIVE, "date_consultation": D(2026, 1, 10),
        "reference_validation": VALIDATION_FICTIVE, "date_validation": D(2026, 2, 1),
        "valide_du": D(2026, 1, 1), "valide_au": None, "statut": RegleConformite.VALIDEE,
    }
    return RegleConformite.objects.create(**{**valeurs, **overrides})


def brouillon(**overrides):
    return regle(statut=RegleConformite.BROUILLON, **overrides)


def evaluer_fictif(**kw):
    """Évalue en acceptant les règles fictives (seulement possible dans les tests)."""
    options = {"code": CODE, "profil": PROFIL, "point_de_depart": D(2026, 3, 1), "aujourd_hui": AUJOURD_HUI}
    with override_settings(CONFORMITE_ACCEPTE_REGLES_FICTIVES=True):
        return evaluer(**{**options, **kw})


class ConstraintTests(TestCase):
    def test_a_fictitious_rule_must_carry_the_marker_in_its_title(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            regle(intitule="Règle de test sans marque")
        self.assertEqual(regle(intitule=f"{MARQUE_FICTIVE} Avec marque").fictive, True)

    def test_a_validated_rule_cannot_be_incomplete(self):
        manques = {"source": "", "reference_validation": "", "date_consultation": None, "date_validation": None,
                   "valide_du": None, "periodicite_mois": None}
        for champ, vide in manques.items():
            with self.subTest(manque=champ), self.assertRaises(IntegrityError), transaction.atomic():
                regle(**{champ: vide})

    def test_a_validated_rule_needs_a_positive_period(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            regle(periodicite_mois=0)

    def test_a_draft_can_be_incomplete(self):
        brouillon(source="", reference_validation="", date_consultation=None, date_validation=None, valide_du=None,
                  periodicite_mois=None)
        self.assertEqual(RegleConformite.objects.get().statut, RegleConformite.BROUILLON)

    def test_validation_cannot_precede_the_consultation_of_the_source(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            regle(date_consultation=D(2026, 3, 1), date_validation=D(2026, 2, 1))

    def test_the_validity_period_cannot_end_before_it_starts(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            regle(valide_du=D(2026, 5, 1), valide_au=D(2026, 4, 30))
        self.assertTrue(regle(version=2, valide_du=D(2026, 5, 1), valide_au=D(2026, 5, 1)).pk)

    def test_a_version_number_is_unique_per_code_and_profile(self):
        regle()
        with self.assertRaises(IntegrityError), transaction.atomic():
            regle()
        self.assertTrue(regle(profil="autre-profil-fictif").pk)
        self.assertTrue(regle(version=2).pk)

    def test_the_version_starts_at_one(self):
        with self.assertRaises(ValidationError):
            regle(version=0).full_clean()


class VersioningTests(TestCase):
    def test_a_validated_rule_cannot_be_modified(self):
        r = regle()
        for champ, valeur in {"source": "autre source", "periodicite_mois": 6, "valide_du": D(2026, 2, 1), "intitule": f"{MARQUE_FICTIVE} Autre"}.items():
            with self.subTest(champ=champ), self.assertRaises(ValidationError):
                setattr(r, champ, valeur)
                r.save()
            r.refresh_from_db()
        self.assertEqual(r.periodicite_mois, 12)

    def test_a_validated_rule_can_only_be_retired_never_sent_back_to_draft(self):
        r = regle()
        r.statut = RegleConformite.BROUILLON
        with self.assertRaises(ValidationError):
            r.save()
        r.refresh_from_db()
        r.statut = RegleConformite.RETIREE
        r.save()
        r.refresh_from_db()
        self.assertEqual(r.statut, RegleConformite.RETIREE)

    def test_a_retired_rule_is_final(self):
        r = regle(statut=RegleConformite.RETIREE)
        r.statut = RegleConformite.VALIDEE
        with self.assertRaises(ValidationError):
            r.save()
        r.refresh_from_db()
        r.source = "changée"
        with self.assertRaises(ValidationError):
            r.save()

    def test_a_draft_can_be_edited_then_validated_when_complete(self):
        r = brouillon(source="")
        r.source = SOURCE_FICTIVE
        r.statut = RegleConformite.VALIDEE
        r.save()
        self.assertEqual(RegleConformite.objects.get().statut, RegleConformite.VALIDEE)

    def test_validating_an_incomplete_draft_is_refused(self):
        r = brouillon(source="")
        r.statut = RegleConformite.VALIDEE
        with self.assertRaises((IntegrityError, ValidationError)), transaction.atomic():
            r.save()
        r.refresh_from_db()
        self.assertEqual(r.statut, RegleConformite.BROUILLON)

    def test_a_stale_draft_cannot_overwrite_a_rule_validated_in_the_meantime(self):
        copie_obsolete = RegleConformite.objects.get(pk=brouillon().pk)      # chargée quand c'était un brouillon
        RegleConformite.objects.filter(pk=copie_obsolete.pk).update(statut=RegleConformite.VALIDEE)  # validée entre-temps
        copie_obsolete.source = "modification tardive"
        with self.assertRaises(ValidationError):
            copie_obsolete.save()
        self.assertEqual(RegleConformite.objects.get(pk=copie_obsolete.pk).source, SOURCE_FICTIVE)
        with self.assertRaises(ValidationError):
            copie_obsolete.delete()
        self.assertTrue(RegleConformite.objects.filter(pk=copie_obsolete.pk).exists())

    @skipUnlessDBFeature("has_select_for_update")
    def test_checking_and_writing_a_rule_happen_under_the_same_lock(self):
        # SQLite ignore le verrou : ce test ne s'exécute que sur PostgreSQL, où il prouve que « FOR UPDATE » part vraiment.
        r = brouillon()
        r.intitule = f"{MARQUE_FICTIVE} Autre intitulé"
        with CaptureQueriesContext(connection) as requetes:
            r.save()
        self.assertTrue(any("FOR UPDATE" in q["sql"] for q in requetes.captured_queries), "save() sans verrou")
        with CaptureQueriesContext(connection) as requetes:
            r.delete()
        self.assertTrue(any("FOR UPDATE" in q["sql"] for q in requetes.captured_queries), "delete() sans verrou")

    def test_clean_gives_form_errors_instead_of_crashes(self):
        r = regle()
        r.source = "modifiée"
        with self.assertRaises(ValidationError):
            r.clean()

    def test_validating_an_incomplete_draft_gives_a_readable_message_naming_what_is_missing(self):
        r = brouillon(source="", periodicite_mois=None)
        r.statut = RegleConformite.VALIDEE
        with self.assertRaises(ValidationError) as ctx:
            r.clean()
        message = " ".join(ctx.exception.messages)
        self.assertIn("la source", message)
        self.assertIn("la périodicité", message)

    def test_only_a_draft_can_be_deleted(self):
        brouillon().delete()
        for statut in (RegleConformite.VALIDEE, RegleConformite.RETIREE):
            with self.subTest(statut=statut):
                r = regle(statut=statut, version=7 if statut == RegleConformite.VALIDEE else 8)
                with self.assertRaises(ValidationError):
                    r.delete()
                self.assertTrue(RegleConformite.objects.filter(pk=r.pk).exists())

    def test_a_new_version_is_how_a_rule_evolves(self):
        regle(valide_au=D(2026, 12, 31))
        regle(version=2, valide_du=D(2027, 1, 1), periodicite_mois=6)
        self.assertEqual(RegleConformite.objects.filter(code=CODE).count(), 2)


class EngineFailClosedTests(TestCase):
    def verifier_indetermine(self, evaluation, *morceaux):
        self.assertIsInstance(evaluation, Evaluation)
        self.assertEqual(evaluation.etat, Etat.INDETERMINE)
        self.assertIsNone(evaluation.prochaine_echeance)
        texte = " ".join(evaluation.motifs).lower()
        self.assertTrue(evaluation.motifs, "un résultat indéterminé doit dire pourquoi")
        for morceau in morceaux:
            self.assertIn(morceau.lower(), texte)

    def test_no_rule_at_all_means_undetermined(self):
        self.verifier_indetermine(evaluer_fictif(), "aucune règle")

    def test_a_draft_is_never_used(self):
        brouillon()
        self.verifier_indetermine(evaluer_fictif(), "aucune version validée")

    def test_a_retired_rule_is_never_used(self):
        regle(statut=RegleConformite.RETIREE)
        self.verifier_indetermine(evaluer_fictif(), "aucune version validée")

    def test_a_fictitious_rule_is_refused_by_default(self):
        regle()
        self.assertEqual(settings.CONFORMITE_ACCEPTE_REGLES_FICTIVES, False)
        resultat = evaluer(CODE, PROFIL, D(2026, 3, 1), AUJOURD_HUI)
        self.verifier_indetermine(resultat, "fictive")

    def test_a_fictitious_rule_works_only_when_the_tests_allow_it(self):
        regle()
        self.assertEqual(evaluer_fictif().etat, Etat.ECHEANCE_CALCULEE)

    def test_the_rule_of_another_profile_is_not_used(self):
        regle(profil="autre-profil-fictif")
        self.verifier_indetermine(evaluer_fictif(), "aucune règle")

    def test_outside_the_validity_period_nothing_is_affirmed(self):
        regle(valide_du=D(2026, 7, 1), valide_au=D(2026, 12, 31))
        self.verifier_indetermine(evaluer_fictif(), "en vigueur")
        RegleConformite.objects.all().update(valide_du=D(2025, 1, 1), valide_au=D(2026, 6, 14))
        self.verifier_indetermine(evaluer_fictif(), "en vigueur")

    def test_the_validity_boundaries_are_inclusive(self):
        regle(valide_du=D(2026, 6, 15), valide_au=D(2026, 6, 15))
        self.assertEqual(evaluer_fictif().etat, Etat.ECHEANCE_CALCULEE)

    def test_two_overlapping_validated_versions_are_an_ambiguity_not_a_choice(self):
        regle(version=1, valide_du=D(2026, 1, 1))
        regle(version=2, valide_du=D(2026, 3, 1))
        self.verifier_indetermine(evaluer_fictif(), "chevauchent")

    def test_sequential_versions_pick_the_one_in_force(self):
        regle(version=1, valide_du=D(2026, 1, 1), valide_au=D(2026, 5, 31), periodicite_mois=12)
        regle(version=2, valide_du=D(2026, 6, 1), periodicite_mois=6)
        resultat = evaluer_fictif()
        self.assertEqual((resultat.etat, resultat.regle.version), (Etat.ECHEANCE_CALCULEE, 2))
        self.assertEqual(resultat.prochaine_echeance, D(2026, 9, 1))

    def test_an_unknown_start_date_is_never_guessed(self):
        regle()
        self.verifier_indetermine(evaluer_fictif(point_de_depart=None), "point de départ")

    def test_a_start_date_in_the_future_is_refused(self):
        regle()
        self.verifier_indetermine(evaluer_fictif(point_de_depart=AUJOURD_HUI + datetime.timedelta(days=1)), "futur")

    def test_the_database_itself_refuses_to_empty_a_validated_rule_even_with_a_direct_update(self):
        regle()
        for champ, vide in {"source": "", "periodicite_mois": None, "date_validation": None}.items():
            with self.subTest(champ=champ), self.assertRaises(IntegrityError), transaction.atomic():
                RegleConformite.objects.all().update(**{champ: vide})   # QuerySet.update contourne save() : la base reste la garde

    def test_if_an_incomplete_rule_ever_got_through_the_engine_still_refuses_it(self):
        regle()
        with mock.patch.object(RegleConformite, "manques", return_value=["la source"]):   # défense en profondeur
            self.verifier_indetermine(evaluer_fictif(), "incomplète")


class EngineCalculationTests(TestCase):
    def test_the_next_due_date_is_the_start_plus_the_period(self):
        regle(periodicite_mois=12)
        resultat = evaluer_fictif(point_de_depart=D(2026, 3, 1))
        self.assertEqual((resultat.etat, resultat.prochaine_echeance), (Etat.ECHEANCE_CALCULEE, D(2027, 3, 1)))

    def test_month_ends_are_clamped_not_overflowed(self):
        regle(periodicite_mois=1)
        self.assertEqual(evaluer_fictif(point_de_depart=D(2026, 1, 31)).prochaine_echeance, D(2026, 2, 28))
        RegleConformite.objects.all().update(periodicite_mois=12)
        self.assertEqual(evaluer_fictif(point_de_depart=D(2024, 2, 29)).prochaine_echeance, D(2025, 2, 28))

    def test_a_day_that_exists_in_the_target_month_is_kept(self):
        regle(periodicite_mois=1)
        self.assertEqual(evaluer_fictif(point_de_depart=D(2026, 3, 31)).prochaine_echeance, D(2026, 4, 30))
        self.assertEqual(evaluer_fictif(point_de_depart=D(2026, 5, 31)).prochaine_echeance, D(2026, 6, 30))
        self.assertEqual(evaluer_fictif(point_de_depart=D(2026, 1, 30)).prochaine_echeance, D(2026, 2, 28))
        self.assertEqual(evaluer_fictif(point_de_depart=D(2025, 7, 29)).prochaine_echeance, D(2025, 8, 29))

    def test_a_long_period_crossing_years_is_exact(self):
        regle(periodicite_mois=25)
        self.assertEqual(evaluer_fictif(point_de_depart=D(2026, 3, 15)).prochaine_echeance, D(2028, 4, 15))

    def test_a_result_carries_everything_needed_to_trace_it(self):
        r = regle()
        resultat = evaluer_fictif()
        self.assertEqual(resultat.regle, r)
        self.assertEqual((resultat.regle.source, resultat.regle.version, resultat.regle.date_validation),
                         (SOURCE_FICTIVE, 1, D(2026, 2, 1)))
        self.assertEqual(resultat.motifs, ())

    def test_the_evaluation_is_immutable(self):
        regle()
        resultat = evaluer_fictif()
        with self.assertRaises(dataclasses.FrozenInstanceError):
            resultat.etat = Etat.INDETERMINE


class NeverCompliantTests(TestCase):
    def test_the_engine_has_no_compliant_state(self):
        self.assertEqual({e.value for e in Etat}, {"echeance_calculee", "indetermine"})
        champs = {f.name for f in dataclasses.fields(Evaluation)}
        self.assertEqual(champs, {"etat", "prochaine_echeance", "regle", "motifs"})

    def test_no_motif_ever_says_compliant(self):
        cas = []
        cas.append(evaluer_fictif())                                    # aucune règle
        regle()
        cas.append(evaluer(CODE, PROFIL, D(2026, 3, 1), AUJOURD_HUI))   # fictive refusée
        cas.append(evaluer_fictif(point_de_depart=None))
        cas.append(evaluer_fictif())
        for evaluation in cas:
            self.assertIsNone(re.search(r"\bconformes?\b", " ".join(evaluation.motifs), re.IGNORECASE))


class NothingIsShippedTests(TestCase):
    def test_a_fresh_database_holds_no_rule(self):
        self.assertEqual(RegleConformite.objects.count(), 0)

    def test_no_migration_of_the_module_inserts_data(self):
        for chemin in (ROOT / "md_conformite" / "migrations").glob("0*.py"):
            texte = chemin.read_text(encoding="utf-8")
            self.assertNotIn("RunPython", texte, chemin.name)
            self.assertNotIn("RunSQL", texte, chemin.name)

    def test_the_fictitious_switch_is_a_constant_off_and_never_read_from_the_environment(self):
        source = (ROOT / "src" / "settings.py").read_text(encoding="utf-8")
        lignes = [ligne for ligne in source.splitlines() if "CONFORMITE_ACCEPTE_REGLES_FICTIVES" in ligne]
        self.assertEqual(len(lignes), 1)
        self.assertRegex(lignes[0], r"^CONFORMITE_ACCEPTE_REGLES_FICTIVES\s*=\s*False\b")
        self.assertNotIn("env", lignes[0].lower())


class AdminTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser("admin", "admin@agence-a.fr", None)
        self.client.force_login(self.admin)
        self.client.raise_request_exception = False

    def test_the_model_is_registered_in_the_admin(self):
        self.assertIn(RegleConformite, admin_site._registry)

    def test_a_validated_rule_opens_without_error_and_an_illegal_change_is_an_error_message(self):
        r = regle()
        url = reverse("admin:md_conformite_regleconformite_change", args=[r.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        reponse = self.client.post(url, {"code": CODE, "version": 1, "profil": PROFIL, "intitule": f"{MARQUE_FICTIVE} X",
                                         "statut": "brouillon"})
        self.assertNotEqual(reponse.status_code, 500)
        r.refresh_from_db()
        self.assertEqual((r.statut, r.source), (RegleConformite.VALIDEE, SOURCE_FICTIVE))

    def test_validating_an_incomplete_draft_in_the_admin_is_an_error_message_not_a_crash(self):
        r = brouillon(source="")
        url = reverse("admin:md_conformite_regleconformite_change", args=[r.pk])
        reponse = self.client.post(url, {
            "code": CODE, "version": 1, "profil": PROFIL, "intitule": f"{MARQUE_FICTIVE} Règle de test", "fictive": "on",
            "statut": "validee", "source": "", "reference_validation": VALIDATION_FICTIVE, "periodicite_mois": 12,
            "date_consultation": "2026-01-10", "date_validation": "2026-02-01", "valide_du": "2026-01-01"})
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "la source")
        r.refresh_from_db()
        self.assertEqual(r.statut, RegleConformite.BROUILLON)

    def test_a_validated_rule_cannot_be_deleted_from_the_admin(self):
        r = regle()
        url = reverse("admin:md_conformite_regleconformite_delete", args=[r.pk])
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.post(url, {"post": "yes"})
        self.assertTrue(RegleConformite.objects.filter(pk=r.pk).exists())

    def test_a_validated_rule_cannot_be_deleted_by_the_bulk_action_of_the_admin_list(self):
        validee, retiree, ebauche = regle(), regle(version=2, statut=RegleConformite.RETIREE), brouillon(version=3)
        self.client.post(reverse("admin:md_conformite_regleconformite_changelist"), {
            "action": "delete_selected", "_selected_action": [validee.pk, retiree.pk], "post": "yes"})
        self.assertEqual(RegleConformite.objects.filter(pk__in=[validee.pk, retiree.pk]).count(), 2)
        self.client.post(reverse("admin:md_conformite_regleconformite_changelist"), {
            "action": "delete_selected", "_selected_action": [ebauche.pk], "post": "yes"})
        self.assertFalse(RegleConformite.objects.filter(pk=ebauche.pk).exists())

    def test_a_draft_can_be_deleted_from_the_admin(self):
        r = brouillon()
        url = reverse("admin:md_conformite_regleconformite_delete", args=[r.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        self.client.post(url, {"post": "yes"})
        self.assertFalse(RegleConformite.objects.filter(pk=r.pk).exists())
