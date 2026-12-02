"""UI-1 : pannes de base de données sur les lectures de l'accueil et du menu, éprouvées par des fautes injectées.

Choix assumé : l'aperçu chiffré (« Vue d'ensemble ») est secondaire ; si sa lecture échoue, l'accueil s'affiche quand même avec ses actions urgentes, un
message visible et une erreur journalisée. Seule une erreur de BASE est absorbée : un défaut de programmation (autre exception) n'est jamais masqué.
Le menu, lui, est indispensable à la page : sa panne donne la page d'erreur 500 du projet, sans détail technique.
"""
import datetime
from unittest import mock

from django.contrib.auth.models import User
from django.db import DatabaseError
from django.test import TestCase
from django.urls import reverse

from core.models import Membre, Organisation, Role
from md_conformite.models import EcheanceConformite
from tests.factories import make

HIER = datetime.date.today() - datetime.timedelta(days=3)


class Base(TestCase):
    def setUp(self):
        self.client.raise_request_exception = False
        self.agence = Organisation.objects.create(nom="A")
        self.user = User.objects.create_user("gestionnaire", "g@x.fr")
        Membre.objects.filter(user=self.user).update(organisation=self.agence, role=Role.GERANT)
        make(EcheanceConformite, self.user, intitule="Contrôle ascenseur", statut="a_faire", date_realisation=None, regle=None,
             point_de_depart=None, date_echeance=HIER)
        self.client.force_login(self.user)

    def accueil(self):
        return self.client.get(reverse("index_annones"))


class PanneDesIndicateursTests(Base):
    def test_a_database_failure_in_the_overview_keeps_the_page_and_the_urgent_actions_and_says_so(self):
        with mock.patch("annonces.home.construire_indicateurs", side_effect=DatabaseError("panne")), \
                self.assertLogs("annonces.home", level="ERROR") as journal:
            reponse = self.accueil()
        html = reponse.content.decode()
        self.assertEqual(reponse.status_code, 200)
        self.assertIn("Action requise", html, "la section des actions urgentes reste affichée")
        self.assertIn("1 échéance de conformité en retard", html)
        self.assertNotIn("Vue d'ensemble", html)
        self.assertIn("momentanément indisponibles", html)
        self.assertTrue(any("indicateurs indisponibles" in ligne for ligne in journal.output))

    def test_the_failure_message_never_exposes_technical_details(self):
        with mock.patch("annonces.home.construire_indicateurs", side_effect=DatabaseError("password=hunter2 sur db-interne")), \
                self.assertLogs("annonces.home", level="ERROR"):
            html = self.accueil().content.decode()
        for secret in ("hunter2", "db-interne", "DatabaseError", "Traceback"):
            self.assertNotIn(secret, html)

    def test_a_programming_error_is_never_swallowed_as_a_database_failure(self):
        with mock.patch("annonces.home.construire_indicateurs", side_effect=RuntimeError("défaut")):
            self.assertEqual(self.accueil().status_code, 500)

    def test_when_everything_works_the_overview_is_shown_and_no_failure_notice_appears(self):
        html = self.accueil().content.decode()
        self.assertIn("Vue d'ensemble", html)
        self.assertNotIn("momentanément indisponibles", html)

    def test_the_failure_flag_is_carried_by_the_home_object(self):
        from annonces.home import construire_accueil
        with mock.patch("annonces.home.construire_indicateurs", side_effect=DatabaseError("panne")), self.assertLogs("annonces.home", level="ERROR"):
            accueil = construire_accueil(self.user)
        self.assertEqual((accueil.indicateurs, accueil.indicateurs_disponibles), ((), False))
        self.assertTrue(construire_accueil(self.user).indicateurs_disponibles)


class PanneDuMenuTests(Base):
    def test_a_database_failure_while_building_the_menu_gives_the_project_error_page_without_details(self):
        with mock.patch("core.navigation.peut", side_effect=DatabaseError("password=hunter2 sur db-interne")):
            reponse = self.accueil()
        html = reponse.content.decode()
        self.assertEqual(reponse.status_code, 500)
        for secret in ("hunter2", "db-interne", "DatabaseError", "Traceback"):
            self.assertNotIn(secret, html)

    def test_a_visitor_never_triggers_the_menu_permission_lookup(self):
        self.client.logout()
        with mock.patch("core.navigation.peut", side_effect=DatabaseError("panne")) as peut:
            reponse = self.accueil()
        self.assertEqual(reponse.status_code, 302)
        peut.assert_not_called()
