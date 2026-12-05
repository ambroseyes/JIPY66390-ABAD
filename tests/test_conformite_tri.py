"""Phase G, lot G1 : tri et recherche de la liste des échéances de conformité (en plus des tests génériques de test_tri_recherche_listes)."""
from datetime import date, timedelta

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from core.models import Membre, Organisation, Role
from md_conformite.models import EcheanceConformite
from md_GED.models import FICHE_DOCUMENT

AUJOURD_HUI = date.today()


def positions(page, *noms):
    html = page.content.decode()
    return [n for n in sorted(noms, key=lambda n: html.index(n) if n in html else 10**9) if n in html]


class ListeEcheancesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        agence = Organisation.objects.create(nom="Agence conformité")
        cls.gerant = User.objects.create_user("gerant-conf", "g@conf.fr", "x")
        Membre.objects.filter(user=cls.gerant).update(organisation=agence, role=Role.GERANT)

    def setUp(self):
        self.client.force_login(self.gerant)

    def echeance(self, intitule, jours, *, faite=False, notes="", pieces=0):
        e = EcheanceConformite.objects.create(
            user=self.gerant, intitule=intitule, date_echeance=AUJOURD_HUI + timedelta(days=jours), notes=notes,
            statut=EcheanceConformite.FAIT if faite else EcheanceConformite.A_FAIRE, date_realisation=AUJOURD_HUI if faite else None)
        for i in range(pieces):
            FICHE_DOCUMENT.objects.create(user=self.gerant, name=f"{intitule}-pièce-{i}", echeance_conformite=e,
                                          fichier=SimpleUploadedFile(f"p{i}.pdf", b"%PDF-1.4 essai", content_type="application/pdf"))
        return e

    def liste(self, **parametres):
        return self.client.get(reverse("liste_echeances_conformite"), parametres)

    def test_without_a_sort_the_open_ones_come_first_nearest_first_then_the_done_ones(self):
        self.echeance("Faite-ancienne", -20, faite=True)
        self.echeance("Ouverte-lointaine", 90)
        self.echeance("Ouverte-proche", 5)
        self.assertEqual(positions(self.liste(), "Ouverte-proche", "Ouverte-lointaine", "Faite-ancienne"),
                         ["Ouverte-proche", "Ouverte-lointaine", "Faite-ancienne"])

    def test_sorting_by_due_date_applies_to_open_and_done_ones_together(self):
        self.echeance("Faite-ancienne", -20, faite=True)
        self.echeance("Ouverte-lointaine", 90)
        self.echeance("Ouverte-proche", 5)
        croissant = positions(self.liste(tri="echeance", sens="asc"), "Ouverte-proche", "Ouverte-lointaine", "Faite-ancienne")
        self.assertEqual(croissant, ["Faite-ancienne", "Ouverte-proche", "Ouverte-lointaine"])
        decroissant = positions(self.liste(tri="echeance", sens="desc"), "Ouverte-proche", "Ouverte-lointaine", "Faite-ancienne")
        self.assertEqual(decroissant, ["Ouverte-lointaine", "Ouverte-proche", "Faite-ancienne"])

    def test_sorting_by_attachments_uses_the_number_of_documents(self):
        self.echeance("Sans-piece", 10)
        self.echeance("Deux-pieces", 20, pieces=2)
        self.echeance("Une-piece", 30, pieces=1)
        decroissant = positions(self.liste(tri="pieces", sens="desc"), "Sans-piece", "Une-piece", "Deux-pieces")
        self.assertEqual(decroissant, ["Deux-pieces", "Une-piece", "Sans-piece"])

    def test_the_search_looks_in_the_notes_as_well_as_in_the_title(self):
        self.echeance("Ramonage", 10, notes="chaudière de la cave")
        self.echeance("Diagnostic", 20, notes="rien de particulier")
        page = self.liste(q="chaudière")
        self.assertEqual(positions(page, "Ramonage", "Diagnostic"), ["Ramonage"])
        self.assertEqual(positions(self.liste(q="diagno"), "Ramonage", "Diagnostic"), ["Diagnostic"])

    def test_the_displayed_status_and_late_marking_survive_sorting_and_searching(self):
        self.echeance("En-retard", -3)
        self.echeance("Dans-les-temps", 30)
        for parametres in ({"tri": "intitule"}, {"q": "retard"}):
            with self.subTest(parametres):
                self.assertContains(self.liste(**parametres), "En retard")

    def test_the_status_and_done_date_columns_are_not_sortable(self):
        self.echeance("Une", 10)
        html = self.liste().content.decode()
        for cle in ("statut", "faite"):
            self.assertNotIn(f"tri={cle}", html)
        # une clé non déclarée est ignorée sans erreur
        self.assertEqual(self.liste(tri="statut", sens="desc").status_code, 200)

    def test_the_search_never_reaches_another_agency(self):
        autre = User.objects.create_user("autre-conf", "a@conf.fr", "x")
        EcheanceConformite.objects.create(user=autre, intitule="Secrète-autre-agence", date_echeance=AUJOURD_HUI)
        self.echeance("Visible", 10)
        self.assertNotContains(self.liste(q="Secrète"), "Secrète-autre-agence")
        self.assertNotContains(self.liste(tri="intitule"), "Secrète-autre-agence")

    def test_the_form_actions_still_appear_with_the_right_to_write(self):
        self.echeance("A-faire", 10)
        page = self.liste(tri="intitule")
        self.assertContains(page, "Marquer comme faite")
