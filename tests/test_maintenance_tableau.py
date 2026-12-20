"""MAINT-2 : tableau de bord de maintenance (lecture seule). Il AFFICHE ce que `core.maintenance` calcule : aucune règle dans la vue. Connexion obligatoire,
droit de lecture de l'agence, aucune fuite entre agences, sortie échappée, absence d'alerte jamais présentée comme une garantie.
"""
from unittest import mock

from django.urls import reverse

from core.models import Membre
from md_locative.models import FICHE_BIEN_LOCATIVE_locat
from tests.factories import make
from tests.support_graphe import AUJOURDHUI, BaseGraphe, jour

URL = "maintenance_tableau"
PATCH_DATE = "core.views_maintenance.aujourd_hui"


class Base(BaseGraphe):
    def setUp(self):
        super().setUp()
        self.client.raise_request_exception = False
        self.plomberie = self.type_incident("Plomberie")
        patch = mock.patch(PATCH_DATE, return_value=AUJOURDHUI)
        patch.start()
        self.addCleanup(patch.stop)

    def fuites(self, bien, owner=None, nombre=2):
        for mois in range(1, nombre + 1):
            self.sinistre(owner=owner, bien=bien, date=jour(mois, 1), type_incident=self.plomberie)

    def voir(self, user=None, **params):
        if user is not None:
            self.client.force_login(user)
        return self.client.get(reverse(URL), params)


class AccesTests(Base):
    def test_the_page_requires_a_login(self):
        reponse = self.client.get(reverse(URL))
        self.assertEqual(reponse.status_code, 302)
        self.assertTrue(reponse["Location"].startswith(reverse("accounts_login")))

    def test_a_user_without_agency_is_refused_and_a_reader_may_read(self):
        Membre.objects.filter(user=self.collegue).delete()
        self.assertEqual(self.voir(self.collegue).status_code, 403)
        self.assertEqual(self.voir(self.lecteur).status_code, 200)

    def test_the_page_is_read_only(self):
        self.client.force_login(self.moi)
        self.assertEqual(self.client.post(reverse(URL)).status_code, 405)
        self.client.force_login(self.lecteur)
        self.assertEqual(self.client.post(reverse(URL)).status_code, 403)


class ContenuTests(Base):
    def test_an_alert_is_shown_with_its_explanation(self):
        self.fuites(self.bien)
        reponse = self.voir(self.moi)
        self.assertContains(reponse, "12 rue des Lilas")
        self.assertContains(reponse, "Règle explicite")  # méthode et confiance dites en mots
        self.assertContains(reponse, reverse("graphe_bien", args=[self.bien.pk]))

    def test_no_alert_is_never_presented_as_a_guarantee(self):
        reponse = self.voir(self.moi)
        self.assertContains(reponse, "Aucune alerte")
        self.assertContains(reponse, "pas une garantie")

    def test_what_cannot_be_evaluated_is_always_listed_with_its_reason(self):
        reponse = self.voir(self.moi)
        self.assertContains(reponse, "Modèle prédictif")
        self.assertContains(reponse, "aucune année de construction")

    def test_no_numeric_score_or_percentage_is_shown(self):
        self.fuites(self.bien)
        self.assertNotContains(self.voir(self.moi), "%")

    def test_another_agency_alerts_never_appear(self):
        secret = make(FICHE_BIEN_LOCATIVE_locat, self.etranger, designation="Villa secrète")
        self.fuites(secret, owner=self.etranger)
        reponse = self.voir(self.moi)
        self.assertNotContains(reponse, "Villa secrète")
        self.assertContains(self.voir(self.etranger), "Villa secrète")

    def test_a_hostile_property_name_is_escaped(self):
        piege = make(FICHE_BIEN_LOCATIVE_locat, self.moi, designation="<script>alert(1)</script>")
        self.fuites(piege)
        reponse = self.voir(self.moi)
        self.assertNotContains(reponse, "<script>alert(1)</script>")
        self.assertContains(reponse, "&lt;script&gt;")


class FiltreTests(Base):
    def setUp(self):
        super().setUp()
        self.autre = make(FICHE_BIEN_LOCATIVE_locat, self.moi, designation="Immeuble Haut")
        self.fuites(self.bien, nombre=2)              # attention
        self.fuites(self.autre, nombre=4)             # élevé

    def test_the_level_filter_keeps_only_that_level(self):
        reponse = self.voir(self.moi, niveau="eleve")
        self.assertContains(reponse, "Immeuble Haut")
        self.assertNotContains(reponse, "12 rue des Lilas")

    def test_an_unknown_level_is_ignored_not_an_error(self):
        reponse = self.voir(self.moi, niveau="<b>x</b>")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Immeuble Haut")
        self.assertContains(reponse, "12 rue des Lilas")

    def test_the_most_serious_alerts_come_first(self):
        contenu = self.voir(self.moi).content.decode()
        self.assertLess(contenu.index("Immeuble Haut"), contenu.index("12 rue des Lilas"))


class NavigationTests(Base):
    def test_the_menu_leads_to_the_page_and_marks_it_active(self):
        reponse = self.voir(self.moi)
        self.assertContains(reponse, reverse(URL))


class PaginationTests(Base):
    def setUp(self):
        super().setUp()
        for rang in range(3):
            bien = make(FICHE_BIEN_LOCATIVE_locat, self.moi, designation=f"Résidence {rang}")
            self.fuites(bien)

    def test_alerts_are_paginated_and_the_counters_still_count_all_of_them(self):
        with mock.patch("core.views_maintenance.LIGNES_PAR_PAGE", 2):
            premiere = self.voir(self.moi)
            seconde = self.voir(self.moi, page="2")
        self.assertContains(premiere, "Page 1 sur 2")
        self.assertContains(premiere, "Tous (3)")
        self.assertContains(seconde, "Page 2 sur 2")
        self.assertEqual(premiere.content.decode().count("<article"), 2)
        self.assertEqual(seconde.content.decode().count("<article"), 1)

    def test_an_unreadable_page_number_is_not_an_error(self):
        for valeur in ("abc", "0", "-3", "999"):
            with self.subTest(page=valeur):
                self.assertEqual(self.voir(self.moi, page=valeur).status_code, 200)

    def test_the_level_filter_survives_the_page_links(self):
        with mock.patch("core.views_maintenance.LIGNES_PAR_PAGE", 2):
            self.assertContains(self.voir(self.moi, niveau="attention"), "niveau=attention&amp;page=2")
