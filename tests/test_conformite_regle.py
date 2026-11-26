"""P5.4 (suite) : relier une échéance de conformité à une règle de la matrice.

Toutes les règles ci-dessous sont FICTIVES (jeu de test) : AUCUNE règle légale réelle ; la matrice livrée est vide. Le lien passe par le
moteur fail-closed : l'échéance prend la date calculée SEULEMENT si le moteur répond avec une règle validée, complète, sourcée, en vigueur
et sans ambiguïté ; sinon rien ne change et le motif est expliqué. L'échéance garde la version précise de la règle appliquée, et la date
de départ utilisée, pour pouvoir être expliquée ; elle ne dit jamais « conforme ».
"""
import datetime
import re
from unittest import mock

from django.contrib.auth.models import User
from django.db import IntegrityError, OperationalError, connection, transaction
from django.db.models import RestrictedError
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from audit.models import Action, AuditEvent
from core.models import Membre, Role
from md_conformite.models import MARQUE_FICTIVE, EcheanceConformite, RegleConformite

D = datetime.date
DAY = datetime.timedelta(days=1)
CODE, PROFIL = "regle-fictive-lien", "profil-fictif"
CONFORME = re.compile(r"\bconformes?\b", re.IGNORECASE)
ACCEPTER_FICTIVES = override_settings(CONFORMITE_ACCEPTE_REGLES_FICTIVES=True)


def regle(**overrides):
    valeurs = {"code": CODE, "version": 1, "profil": PROFIL, "intitule": f"{MARQUE_FICTIVE} Règle de lien", "fictive": True,
               "periodicite_mois": 12, "source": "SOURCE FICTIVE : exemple de test", "date_consultation": D(2020, 1, 10),
               "reference_validation": "VALIDATION FICTIVE DE TEST", "date_validation": D(2020, 2, 1),
               "valide_du": D(2020, 1, 1), "statut": RegleConformite.VALIDEE}
    return RegleConformite.objects.create(**{**valeurs, **overrides})


class Base(TestCase):
    def setUp(self):
        self.client.raise_request_exception = False
        self.alice = User.objects.create_user("alice", "alice@agence-a.fr")     # gérante, agence A
        self.bob = User.objects.create_user("bob", "bob@agence-a.fr")           # collaborateur, agence A
        self.lea = User.objects.create_user("lea", "lea@agence-a.fr")           # lecture seule, agence A
        self.carol = User.objects.create_user("carol", "carol@agence-c.fr")     # gérante, agence C
        agence = self.alice.membre.organisation
        Membre.objects.filter(user=self.bob).update(organisation=agence, role=Role.COLLABORATEUR)
        Membre.objects.filter(user=self.lea).update(organisation=agence, role=Role.LECTURE_SEULE)
        self.today = timezone.localdate()
        self.depart = self.today - 100 * DAY
        self.echeance = EcheanceConformite.objects.create(user=self.alice, intitule="Contrôle", date_echeance=self.today + 5 * DAY)

    def url(self, route):
        return reverse(route, args=[self.echeance.pk])

    def relier(self, regle_pk, depart=None, client=None):
        return (client or self.client).post(self.url("relier_echeance_regle"), {
            "regle": regle_pk, "point_de_depart": (depart or self.depart).isoformat()})

    def detail(self):
        return self.client.get(self.url("detail_echeance_conformite")).content.decode()


class ModelTests(Base):
    def test_the_link_is_optional_and_a_rule_in_use_cannot_be_deleted(self):
        self.assertIsNone(self.echeance.regle)
        r = regle()
        EcheanceConformite.objects.filter(pk=self.echeance.pk).update(regle=r, point_de_depart=self.depart)
        with self.assertRaises(RestrictedError):
            RegleConformite.objects.filter(pk=r.pk).delete()

    def test_the_database_requires_the_rule_and_the_start_date_together(self):
        r = regle()
        with self.assertRaises(IntegrityError), transaction.atomic():
            EcheanceConformite.objects.filter(pk=self.echeance.pk).update(regle=r)
        with self.assertRaises(IntegrityError), transaction.atomic():
            EcheanceConformite.objects.filter(pk=self.echeance.pk).update(point_de_depart=self.depart)


class OfferTests(Base):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.alice)

    def test_an_empty_matrix_says_so_and_offers_nothing(self):
        page = self.detail()
        self.assertIn("matrice réglementaire est vide", page)
        self.assertNotIn(self.url("relier_echeance_regle"), page)

    def test_a_fictitious_rule_is_never_offered_outside_the_tests(self):
        regle()
        self.assertIn("matrice réglementaire est vide", self.detail())
        self.assertNotIn("Règle de lien", self.detail())

    @ACCEPTER_FICTIVES
    def test_a_validated_rule_is_offered_once_whatever_its_versions(self):
        regle(version=1, valide_au=D(2024, 12, 31))
        regle(version=2, valide_du=D(2025, 1, 1))
        page = self.detail()
        self.assertEqual(page.count("Règle de lien"), 1)
        self.assertIn(self.url("relier_echeance_regle"), page)

    @ACCEPTER_FICTIVES
    def test_drafts_and_retired_rules_are_not_offered(self):
        regle(statut=RegleConformite.BROUILLON, code="brouillon-fictif", intitule=f"{MARQUE_FICTIVE} Brouillon exclu")
        regle(statut=RegleConformite.RETIREE, code="retiree-fictive", intitule=f"{MARQUE_FICTIVE} Retirée exclue")
        page = self.detail()
        self.assertNotIn("Brouillon exclu", page)
        self.assertNotIn("Retirée exclue", page)


@ACCEPTER_FICTIVES
class LinkTests(Base):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.bob)

    def test_linking_computes_the_date_keeps_the_exact_version_and_is_audited(self):
        r = regle()
        depart_fixe = D(2025, 1, 31)                      # périodicité 12 mois : 31 janvier 2025 donne le 31 janvier 2026
        reponse = self.relier(r.pk, depart=depart_fixe)
        self.assertEqual(reponse.status_code, 302)
        self.echeance.refresh_from_db()
        self.assertEqual((self.echeance.regle, self.echeance.point_de_depart), (r, depart_fixe))
        self.assertEqual(self.echeance.date_echeance, D(2026, 1, 31))
        evenement = AuditEvent.objects.get(action=Action.ECHEANCE_CONFORMITE, details__operation="regle_liee")
        self.assertEqual((evenement.details["regle"], evenement.details["version"]), (CODE, 1))
        self.assertNotIn("SOURCE FICTIVE", str(evenement.details))

    def test_the_detail_page_shows_the_rule_its_source_and_never_says_compliant(self):
        r = regle()
        self.relier(r.pk)
        page = self.detail()
        self.assertIn("SOURCE FICTIVE : exemple de test", page)
        self.assertIn(f"{CODE} v1", page)
        self.assertIn(self.depart.strftime("%d/%m/%Y"), page)
        self.assertIsNone(CONFORME.search(page), "la page ne doit jamais dire « conforme »")

    def test_linking_again_after_a_new_version_takes_the_version_in_force(self):
        regle(version=1, valide_au=D(2024, 12, 31), periodicite_mois=12)
        nouvelle = regle(version=2, valide_du=D(2025, 1, 1), periodicite_mois=6)
        self.relier(nouvelle.pk)
        self.echeance.refresh_from_db()
        self.assertEqual(self.echeance.regle, nouvelle)

    def test_an_undetermined_engine_changes_nothing_and_explains_why(self):
        r = regle(valide_du=D(2020, 1, 1), valide_au=D(2020, 12, 31))            # plus en vigueur aujourd'hui
        reponse = self.relier(r.pk)
        self.assertEqual(reponse.status_code, 302)
        self.echeance.refresh_from_db()
        self.assertEqual((self.echeance.regle, self.echeance.point_de_depart), (None, None))
        suivi = self.client.get(self.url("detail_echeance_conformite"))
        self.assertIn("en vigueur", " ".join(str(m) for m in suivi.context["messages"]))
        self.assertFalse(AuditEvent.objects.filter(details__operation="regle_liee").exists())

    def test_two_overlapping_versions_are_an_ambiguity_not_a_choice(self):
        regle(version=1)
        deuxieme = regle(version=2, valide_du=D(2021, 1, 1))
        self.relier(deuxieme.pk)
        self.echeance.refresh_from_db()
        self.assertIsNone(self.echeance.regle)

    def test_a_forged_rule_a_draft_or_a_retired_one_is_refused(self):
        brouillon = regle(code="b-fictif", statut=RegleConformite.BROUILLON)
        retiree = regle(code="r-fictif", statut=RegleConformite.RETIREE)
        for pk in (brouillon.pk, retiree.pk, 987654, "pas-un-nombre", ""):
            with self.subTest(regle=pk):
                self.relier(pk)
                self.echeance.refresh_from_db()
                self.assertIsNone(self.echeance.regle)

    def test_a_fictitious_rule_is_refused_when_the_tests_do_not_allow_it(self):
        r = regle()
        with override_settings(CONFORMITE_ACCEPTE_REGLES_FICTIVES=False):
            self.relier(r.pk)
        self.echeance.refresh_from_db()
        self.assertIsNone(self.echeance.regle)

    def test_the_start_date_must_be_plausible(self):
        r = regle()
        for depart in ("", "pas une date", (self.today + DAY).isoformat(), "1800-01-01"):
            with self.subTest(depart=depart):
                reponse = self.client.post(self.url("relier_echeance_regle"), {"regle": r.pk, "point_de_depart": depart}, follow=True)
                self.echeance.refresh_from_db()
                self.assertIsNone(self.echeance.regle)
                # refusée par le formulaire (première ligne de défense), pas seulement par le moteur
                self.assertIn("Choisissez une règle proposée", " ".join(str(m) for m in reponse.context["messages"]))

    def test_a_done_deadline_cannot_be_linked(self):
        r = regle()
        EcheanceConformite.objects.filter(pk=self.echeance.pk).update(statut="fait", date_realisation=self.today)
        self.relier(r.pk)
        self.echeance.refresh_from_db()
        self.assertIsNone(self.echeance.regle)

    def test_it_never_works_with_a_get_and_another_agency_gets_a_404(self):
        r = regle()
        self.assertEqual(self.client.get(self.url("relier_echeance_regle")).status_code, 405)
        self.client.force_login(self.carol)
        self.assertEqual(self.relier(r.pk, client=self.client).status_code, 404)

    def test_an_unknown_deadline_is_a_404(self):
        r = regle()
        reponse = self.client.post(reverse("relier_echeance_regle", args=[987654]),
                                   {"regle": r.pk, "point_de_depart": self.depart.isoformat()})
        self.assertEqual(reponse.status_code, 404)

    def test_read_only_user_cannot_link(self):
        r = regle()
        self.client.force_login(self.lea)
        self.assertEqual(self.relier(r.pk).status_code, 403)
        self.echeance.refresh_from_db()
        self.assertIsNone(self.echeance.regle)


@ACCEPTER_FICTIVES
class DatabaseFailureTests(Base):
    """Injection de panne : chaque accès à la base des nouvelles vues répond par la page 500 SANS détail, ne change rien, n'audite rien."""
    PANNE = "base indisponible /var/interne/secret-disque"

    def setUp(self):
        super().setUp()
        self.client.force_login(self.alice)

    def verifier_page_500_propre(self, reponse):
        self.assertEqual(reponse.status_code, 500)
        page = reponse.content.decode()
        self.assertNotIn("secret-disque", page)
        self.assertNotIn("base indisponible", page)
        self.assertNotIn("OperationalError", page)

    def etat(self):
        self.echeance.refresh_from_db()
        return (self.echeance.regle_id, self.echeance.point_de_depart, self.echeance.date_echeance, AuditEvent.objects.count())

    def test_a_failure_while_saving_the_link_changes_nothing_audits_nothing_and_leaks_nothing(self):
        r = regle()
        avant = self.etat()
        with mock.patch.object(EcheanceConformite, "save", side_effect=OperationalError(self.PANNE)):
            self.verifier_page_500_propre(self.relier(r.pk))
        self.assertEqual(self.etat(), avant)

    def test_a_failure_while_saving_the_detach_leaves_the_link_and_audits_nothing(self):
        self.relier(regle().pk)
        avant = self.etat()
        self.assertIsNotNone(avant[0])
        with mock.patch.object(EcheanceConformite, "save", side_effect=OperationalError(self.PANNE)):
            self.verifier_page_500_propre(self.client.post(self.url("detacher_echeance_regle")))
        self.assertEqual(self.etat(), avant)

    def test_a_failure_of_the_locked_read_is_handled_the_same_way_in_both_views(self):
        r = regle()
        avant = self.etat()
        with mock.patch("md_conformite.views._echeance_verrouillee", side_effect=OperationalError(self.PANNE)):
            self.verifier_page_500_propre(self.relier(r.pk))
            self.verifier_page_500_propre(self.client.post(self.url("detacher_echeance_regle")))
        self.assertEqual(self.etat(), avant)

    def test_a_failure_reading_the_proposable_rules_is_handled_on_the_page_and_on_the_link(self):
        r = regle()
        avant = self.etat()
        with mock.patch("md_conformite.views.regles_proposables", side_effect=OperationalError(self.PANNE)):
            self.verifier_page_500_propre(self.client.get(self.url("detail_echeance_conformite")))
            self.verifier_page_500_propre(self.relier(r.pk))
        self.assertEqual(self.etat(), avant)

    def test_a_failure_of_the_engine_read_changes_nothing(self):
        r = regle()
        avant = self.etat()
        with mock.patch("md_conformite.views.evaluer", side_effect=OperationalError(self.PANNE)):
            self.verifier_page_500_propre(self.relier(r.pk))
        self.assertEqual(self.etat(), avant)


@ACCEPTER_FICTIVES
class StaleRuleTests(Base):
    """Une règle retirée ou plus en vigueur ne doit pas rester présentée comme la base solide d'une échéance."""
    AVERTISSEMENT = "n'est plus couverte par une règle en vigueur"

    def setUp(self):
        super().setUp()
        self.client.force_login(self.alice)
        self.r = regle()
        self.relier(self.r.pk)

    def avertissements(self):
        return self.detail().count("n&#x27;est plus couverte par une règle en vigueur") + self.detail().count(self.AVERTISSEMENT)

    def test_a_rule_in_force_raises_no_warning(self):
        self.assertEqual(self.avertissements(), 0)

    def test_a_retired_rule_is_flagged_on_the_page_of_the_deadline(self):
        RegleConformite.objects.filter(pk=self.r.pk).update(statut=RegleConformite.RETIREE)
        self.assertGreater(self.avertissements(), 0)

    def test_a_rule_whose_validity_ended_is_flagged_too(self):
        RegleConformite.objects.filter(pk=self.r.pk).update(valide_au=self.today - DAY)
        self.assertGreater(self.avertissements(), 0)

    def test_the_last_day_of_validity_is_still_in_force(self):
        RegleConformite.objects.filter(pk=self.r.pk).update(valide_au=self.today)
        self.assertEqual(self.avertissements(), 0)

    def test_the_detail_page_reads_the_rules_table_exactly_twice(self):
        # la règle de l'échéance (clé étrangère, réutilisée par le contrôle de péremption) + les règles proposables : pas une de plus
        with CaptureQueriesContext(connection) as requetes:
            self.assertEqual(self.client.get(self.url("detail_echeance_conformite")).status_code, 200)
        sur_les_regles = [q for q in requetes.captured_queries if "md_conformite_regleconformite" in q["sql"]]
        self.assertEqual(len(sur_les_regles), 2)

    def test_the_warning_still_never_says_compliant(self):
        RegleConformite.objects.filter(pk=self.r.pk).update(statut=RegleConformite.RETIREE)
        self.assertIsNone(CONFORME.search(self.detail()))


@ACCEPTER_FICTIVES
class AuditKeysTests(Base):
    def test_every_key_recorded_by_linking_and_detaching_passes_the_audit_key_check(self):
        from audit.services import FORBIDDEN_KEY_FRAGMENTS, _check_details
        self.client.force_login(self.alice)
        self.relier(regle().pk)
        self.client.post(self.url("detacher_echeance_regle"))
        evenements = list(AuditEvent.objects.filter(action=Action.ECHEANCE_CONFORMITE, details__operation__in=["regle_liee", "regle_detachee"]))
        self.assertEqual(len(evenements), 2)
        for evenement in evenements:
            _check_details(evenement.details)                              # lève ValueError si une clé est interdite
            for cle in evenement.details:
                self.assertFalse(any(f in cle.lower() for f in FORBIDDEN_KEY_FRAGMENTS), cle)


@ACCEPTER_FICTIVES
class DetachAndEditTests(Base):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.alice)
        self.r = regle()
        self.relier(self.r.pk)
        self.echeance.refresh_from_db()
        self.date_calculee = self.echeance.date_echeance

    def test_detaching_removes_the_link_keeps_the_date_and_is_audited(self):
        self.client.post(self.url("detacher_echeance_regle"))
        self.echeance.refresh_from_db()
        self.assertEqual((self.echeance.regle, self.echeance.point_de_depart, self.echeance.date_echeance),
                         (None, None, self.date_calculee))
        self.assertTrue(AuditEvent.objects.filter(details__operation="regle_detachee").exists())

    def test_detaching_a_deadline_without_rule_changes_nothing_and_is_not_audited(self):
        self.client.post(self.url("detacher_echeance_regle"))
        avant = AuditEvent.objects.count()        # la piste d'audit ne se vide pas : on compte avant et après
        reponse = self.client.post(self.url("detacher_echeance_regle"), follow=True)
        self.assertEqual(reponse.status_code, 200)                    # une redirection expliquée, jamais une erreur 500
        self.assertIn("pas de règle appliquée", " ".join(str(m) for m in reponse.context["messages"]))
        self.assertEqual(AuditEvent.objects.count(), avant)

    def test_a_linked_deadline_date_cannot_be_edited_by_hand(self):
        self.client.post(reverse("modifier_echeance_conformite", args=[self.echeance.pk]), {
            "intitule": "Nouvel intitulé", "date_echeance": (self.today + 400 * DAY).isoformat(), "notes": ""})
        self.echeance.refresh_from_db()
        self.assertEqual((self.echeance.intitule, self.echeance.date_echeance), ("Nouvel intitulé", self.date_calculee))

    def test_the_title_of_a_linked_deadline_stays_editable_even_if_its_calculated_date_is_very_old(self):
        ancienne = self.today - 4500 * DAY                                  # plus de dix ans : refusée si c'était une saisie
        EcheanceConformite.objects.filter(pk=self.echeance.pk).update(date_echeance=ancienne)
        reponse = self.client.post(reverse("modifier_echeance_conformite", args=[self.echeance.pk]), {
            "intitule": "Intitulé corrigé", "date_echeance": ancienne.isoformat(), "notes": ""})
        self.assertEqual(reponse.status_code, 302)
        self.echeance.refresh_from_db()
        self.assertEqual((self.echeance.intitule, self.echeance.date_echeance), ("Intitulé corrigé", ancienne))

    def test_after_detaching_the_date_is_editable_again(self):
        self.client.post(self.url("detacher_echeance_regle"))
        nouvelle = self.today + 400 * DAY
        self.client.post(reverse("modifier_echeance_conformite", args=[self.echeance.pk]), {
            "intitule": "Contrôle", "date_echeance": nouvelle.isoformat(), "notes": ""})
        self.echeance.refresh_from_db()
        self.assertEqual(self.echeance.date_echeance, nouvelle)

    def test_a_linked_deadline_can_still_be_marked_done_deleted_and_the_rule_stays(self):
        self.client.post(self.url("marquer_echeance_faite"))
        self.echeance.refresh_from_db()
        self.assertEqual((self.echeance.statut, self.echeance.regle), ("fait", self.r))
        self.client.post(self.url("supprimer_echeance_conformite"))
        self.assertFalse(EcheanceConformite.objects.filter(pk=self.echeance.pk).exists())
        self.assertTrue(RegleConformite.objects.filter(pk=self.r.pk).exists())
