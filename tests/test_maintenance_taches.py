"""MAINT-2b : une alerte de maintenance devient une tâche (moteur AUTO-1) ; la clôture est VÉRIFIÉE par recalcul de l'alerte, jamais crue sur parole.
Une suggestion (niveau assisté) : le système n'exécute rien. L'historique des alertes est celui des tâches (les alertes elles-mêmes ne sont pas conservées).
"""
import datetime
from unittest import mock

from django.urls import reverse

from core import taches
from core.machine import TransitionRefusee
from core.maintenance import evaluer
from core.maintenance_taches import (
    ACTION,
    MOTIF_TOUJOURS_ACTIVE,
    cle_de,
    proposer_depuis_alerte,
)
from core.models import Tache
from md_locative.models import FICHE_BIEN_LOCATIVE_locat
from tests.factories import make
from tests.support_graphe import AUJOURDHUI, BaseGraphe, jour

PATCH_DATE = "core.views_maintenance.aujourd_hui"
AUJOURDHUI_HEURE = datetime.datetime(2026, 12, 1, 9, 0, tzinfo=datetime.UTC)


class Base(BaseGraphe):
    def setUp(self):
        super().setUp()
        self.client.raise_request_exception = False
        self.plomberie = self.type_incident("Plomberie")
        self.sinistres = [self.sinistre(date=jour(mois, 1), type_incident=self.plomberie) for mois in (3, 9)]
        for cible in (PATCH_DATE, "core.maintenance_taches.aujourd_hui"):
            patch = mock.patch(cible, return_value=AUJOURDHUI)
            patch.start()
            self.addCleanup(patch.stop)

    def alerte(self, user=None):
        (alerte,) = [a for a in evaluer(user or self.moi, AUJOURDHUI).alertes if a.code == "incidents_repetitifs"]
        return alerte

    def resoudre(self):
        for sinistre in self.sinistres:
            sinistre.delete()

    def donnees(self, alerte=None):
        alerte = alerte or self.alerte()
        return {"code": alerte.code, "cle": alerte.cle}


class ServiceTests(Base):
    def test_an_alert_becomes_one_assisted_task_and_asking_twice_creates_no_second(self):
        alerte = self.alerte()
        tache, creee = proposer_depuis_alerte(self.moi, alerte.code, alerte.cle, maintenant=AUJOURDHUI_HEURE)
        self.assertTrue(creee)
        self.assertEqual((tache.code_action, tache.niveau, tache.statut, tache.organisation), (ACTION, "assiste", "proposee", self.agence))
        self.assertEqual(tache.cle, cle_de(alerte.code, alerte.cle))
        self.assertIn(alerte.titre, tache.titre)
        autre, creee = proposer_depuis_alerte(self.moi, alerte.code, alerte.cle, maintenant=AUJOURDHUI_HEURE)
        self.assertEqual((autre.pk, creee, Tache.objects.count()), (tache.pk, False, 1))

    def test_an_unknown_alert_creates_nothing(self):
        with self.assertRaises(LookupError):
            proposer_depuis_alerte(self.moi, "incidents_repetitifs", "inconnue", maintenant=AUJOURDHUI_HEURE)
        self.assertEqual(Tache.objects.count(), 0)

    def test_an_alert_of_another_agency_cannot_be_turned_into_a_task(self):
        secret = make(FICHE_BIEN_LOCATIVE_locat, self.etranger, designation="Villa secrète")
        for mois in (3, 9):
            self.sinistre(owner=self.etranger, bien=secret, date=jour(mois, 1), type_incident=self.plomberie)
        autre = self.alerte(self.etranger)
        with self.assertRaises(LookupError):
            proposer_depuis_alerte(self.moi, autre.code, autre.cle, maintenant=AUJOURDHUI_HEURE)

    def test_closing_is_refused_while_the_alert_still_exists(self):
        alerte = self.alerte()
        tache, _ = proposer_depuis_alerte(self.moi, alerte.code, alerte.cle, maintenant=AUJOURDHUI_HEURE)
        with self.assertRaises(TransitionRefusee) as refus:
            taches.acquitter(self.moi, tache, maintenant=AUJOURDHUI_HEURE)
        self.assertIn(MOTIF_TOUJOURS_ACTIVE, str(refus.exception))
        tache.refresh_from_db()
        self.assertEqual(tache.statut, "proposee")

    def test_closing_is_accepted_once_a_recalculation_no_longer_raises_the_alert(self):
        alerte = self.alerte()
        tache, _ = proposer_depuis_alerte(self.moi, alerte.code, alerte.cle, maintenant=AUJOURDHUI_HEURE)
        self.resoudre()
        taches.acquitter(self.moi, tache, maintenant=AUJOURDHUI_HEURE)
        tache.refresh_from_db()
        self.assertEqual(tache.statut, "terminee")

    def test_the_recalculation_only_looks_at_the_agency_of_the_task(self):
        alerte = self.alerte()
        tache, _ = proposer_depuis_alerte(self.moi, alerte.code, alerte.cle, maintenant=AUJOURDHUI_HEURE)
        self.resoudre()
        secret = make(FICHE_BIEN_LOCATIVE_locat, self.etranger, designation="Autre")
        for mois in (3, 9):
            self.sinistre(owner=self.etranger, bien=secret, date=jour(mois, 1), type_incident=self.plomberie)
        taches.acquitter(self.moi, tache, maintenant=AUJOURDHUI_HEURE)
        tache.refresh_from_db()
        self.assertEqual(tache.statut, "terminee")


class VuesTests(Base):
    def creer(self, user, donnees=None):
        self.client.force_login(user)
        return self.client.post(reverse("maintenance_creer_tache"), donnees or self.donnees())

    def test_a_collaborator_creates_the_task_and_is_sent_back_to_the_dashboard(self):
        reponse = self.creer(self.collegue)
        self.assertRedirects(reponse, reverse("maintenance_tableau"), fetch_redirect_response=False)
        self.assertEqual(Tache.objects.filter(code_action=ACTION, organisation=self.agence).count(), 1)

    def test_a_reader_cannot_create_a_task_and_a_get_is_not_allowed(self):
        self.assertEqual(self.creer(self.lecteur).status_code, 403)
        self.assertEqual(Tache.objects.count(), 0)
        self.client.force_login(self.moi)
        self.assertEqual(self.client.get(reverse("maintenance_creer_tache")).status_code, 405)

    def test_an_anonymous_visitor_is_sent_to_the_login(self):
        reponse = self.client.post(reverse("maintenance_creer_tache"), self.donnees())
        self.assertEqual(reponse.status_code, 302)
        self.assertTrue(reponse["Location"].startswith(reverse("accounts_login")))

    def test_an_unknown_alert_is_a_404_and_an_oversized_key_is_not_an_error(self):
        self.assertEqual(self.creer(self.moi, {"code": "incidents_repetitifs", "cle": "x"}).status_code, 404)
        self.assertEqual(self.creer(self.moi, {"code": "y" * 5000, "cle": "x" * 5000}).status_code, 404)
        self.assertEqual(self.creer(self.moi, {"autre": "1"}).status_code, 404)

    def test_the_dashboard_offers_the_button_to_writers_only_and_then_shows_the_task(self):
        self.client.force_login(self.moi)
        self.assertContains(self.client.get(reverse("maintenance_tableau")), "Créer une tâche")
        self.client.force_login(self.lecteur)
        self.assertNotContains(self.client.get(reverse("maintenance_tableau")), "Créer une tâche")
        self.creer(self.moi)
        page = self.client.get(reverse("maintenance_tableau"))
        self.assertContains(page, "Tâches de maintenance")
        self.assertContains(page, "proposee")

    def test_another_agency_tasks_never_appear_on_the_dashboard(self):
        Tache.objects.create(organisation=self.autre_agence, code_action=ACTION, titre="Tâche secrète B", cle="k", niveau="assiste",
                             echeance_validation=AUJOURDHUI_HEURE, execution_prevue_le=AUJOURDHUI_HEURE)
        self.client.force_login(self.moi)
        self.assertNotContains(self.client.get(reverse("maintenance_tableau")), "Tâche secrète B")

    def test_marking_done_is_refused_while_the_alert_persists_then_accepted_after_resolution(self):
        self.creer(self.moi)
        tache = Tache.objects.get()
        url = reverse("maintenance_acquitter_tache", args=[tache.pk])
        self.client.force_login(self.moi)
        self.assertRedirects(self.client.post(url), reverse("maintenance_tableau"), fetch_redirect_response=False)
        tache.refresh_from_db()
        self.assertEqual(tache.statut, "proposee")
        self.resoudre()
        self.client.post(url)
        tache.refresh_from_db()
        self.assertEqual(tache.statut, "terminee")

    def test_marking_done_needs_the_right_to_write_and_the_same_agency(self):
        self.creer(self.moi)
        tache = Tache.objects.get()
        url = reverse("maintenance_acquitter_tache", args=[tache.pk])
        self.client.force_login(self.lecteur)
        self.assertEqual(self.client.post(url).status_code, 403)
        self.client.force_login(self.etranger)
        self.assertEqual(self.client.post(url).status_code, 404)
        self.client.force_login(self.moi)
        self.assertEqual(self.client.get(url).status_code, 405)



class PanneDeBaseTests(Base):
    def test_a_database_outage_gives_a_503_not_a_traceback(self):
        from django.db import DatabaseError

        self.client.force_login(self.moi)
        with mock.patch("core.views_maintenance.proposer_depuis_alerte", side_effect=DatabaseError("hors service")):
            reponse = self.client.post(reverse("maintenance_creer_tache"), self.donnees())
        self.assertEqual((reponse.status_code, reponse["Retry-After"]), (503, "30"))
        self.assertNotIn("hors service", reponse.content.decode())

    def test_the_dashboard_also_degrades_to_a_503(self):
        from django.db import DatabaseError

        self.client.force_login(self.moi)
        with mock.patch("core.views_maintenance.evaluer", side_effect=DatabaseError("hors service")):
            reponse = self.client.get(reverse("maintenance_tableau"))
        self.assertEqual(reponse.status_code, 503)
        self.assertNotIn("hors service", reponse.content.decode())
