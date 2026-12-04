"""Phase C, lot C4a : les listes d'entités sont paginées (le nombre de lignes affichées est borné)."""
import re
from datetime import date, timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from core.models import Membre, Organisation, Role
from md_GED.models import FICHE_CLASSEUR
from md_conformite.models import EcheanceConformite
from md_cptable.models import (FICHE_CLASSE_COMPTABLE, FICHE_COMPTE_COMPTABLE, FICHE_JOURNAL_COMPTABLE,
                               FICHE_PAIEMENT_CARTE_BANCAIRE, FICHE_TYPE_COMPTABILITE, OPERATION_DIVERSE)
from md_extranet.models import FICHE_EXTRANET
from md_finance.models import FICHE_PRET_IMMOBILIER
from md_locative.models import FICHE_PROPRIETAIRE_locat
from md_reg.models import FICHE_PROJET_MANDAT
from md_travaux.models import FICHE_DOSSIER_TRAVAUX
from tests.factories import make

AUJOURD_HUI = date.today()

# nom : (route de la liste, fabrique d'une ligne pour un propriétaire de fiches)
LISTES = {
    "travaux": ("liste_dossier_travaux", lambda u: make(FICHE_DOSSIER_TRAVAUX, u)),
    "extranet": ("list_extranet", lambda u: make(FICHE_EXTRANET, u)),
    "prets": ("list_prets", lambda u: make(FICHE_PRET_IMMOBILIER, u)),
    "classes": ("list_classe_comptable", lambda u: make(FICHE_CLASSE_COMPTABLE, u)),
    "comptes": ("list_cpt_comptable", lambda u: make(FICHE_COMPTE_COMPTABLE, u)),
    "types": ("list_typCpt_comptable", lambda u: make(FICHE_TYPE_COMPTABILITE, u)),
    "journaux": ("list_journalCpt_comptable", lambda u: make(FICHE_JOURNAL_COMPTABLE, u)),
    "od": ("list_ODCpt_comptable", lambda u: make(OPERATION_DIVERSE, u)),
    "api": ("list_APIs", lambda u: make(FICHE_PAIEMENT_CARTE_BANCAIRE, u)),
    "mandats": ("liste_mandat", lambda u: make(FICHE_PROJET_MANDAT, u, is_mandat=True)),
    "projets": ("liste_projet_mandat", lambda u: make(FICHE_PROJET_MANDAT, u, is_mandat=False)),
    "proprietaires": ("liste_proprietaires", lambda u: make(FICHE_PROPRIETAIRE_locat, u)),
    "classeurs": ("list_classGD", lambda u: make(FICHE_CLASSEUR, u)),
    "conformite": ("liste_echeances_conformite", lambda u: make(
        EcheanceConformite, u, statut="a_faire", date_realisation=None, regle=None, point_de_depart=None, date_echeance=AUJOURD_HUI + timedelta(days=5))),
}


def lignes_du_tableau(page) -> int:
    corps = re.search(r"<tbody>(.*?)</tbody>", page.content.decode(), re.S)
    return len(re.findall(r"<tr[ >]", corps.group(1))) if corps else 0


class ComportementDeLaPagination:
    """Scénarios communs ; une classe de test est générée par liste (chacune a sa propre base : les fabriques créent des parents partagés)."""
    NOM = ""

    @classmethod
    def setUpTestData(cls):
        cls.agence = Organisation.objects.create(nom="Agence pagination")
        cls.gerant = User.objects.create_user("gerant-pages", "g@pages.fr", "x")
        Membre.objects.filter(user=cls.gerant).update(organisation=cls.agence, role=Role.GERANT)
        cls.autre = User.objects.create_user("autre-pages", "a@pages.fr", "x")

    def setUp(self):
        self.client.force_login(self.gerant)
        self.client.raise_request_exception = False
        self.route, self.fabrique = LISTES[self.NOM]

    def liste(self, **parametres):
        return self.client.get(reverse(self.route), parametres)

    def creer(self, proprietaire, nombre):
        for _ in range(nombre):
            self.fabrique(proprietaire)

    def test_it_shows_one_page_of_rows_then_the_rest(self):
        self.creer(self.gerant, 3)
        with patch("core.pagination.LIGNES_PAR_PAGE", 2):
            premiere, seconde = self.liste(), self.liste(page=2)
        self.assertEqual((premiere.status_code, seconde.status_code), (200, 200))
        self.assertEqual(lignes_du_tableau(premiere), 2)
        self.assertEqual(lignes_du_tableau(seconde), 1)
        self.assertContains(premiere, 'aria-label="Pagination"')
        self.assertContains(premiere, "Page 1 sur 2 (3 éléments)")
        self.assertContains(seconde, "Page 2 sur 2")

    def test_a_short_list_has_no_pagination_and_shows_every_row(self):
        self.creer(self.gerant, 3)
        page = self.liste()
        self.assertEqual(lignes_du_tableau(page), 3)
        self.assertNotContains(page, 'aria-label="Pagination"')

    def test_a_wrong_page_number_is_never_an_error(self):
        self.creer(self.gerant, 3)
        with patch("core.pagination.LIGNES_PAR_PAGE", 2):
            for demande in ("abc", "0", "-3", "999", ""):
                self.assertEqual(self.liste(page=demande).status_code, 200, demande)
            self.assertEqual(lignes_du_tableau(self.liste(page="999")), 1)

    def test_another_agency_rows_are_neither_shown_nor_counted(self):
        self.creer(self.gerant, 1)
        self.creer(self.autre, 3)
        with patch("core.pagination.LIGNES_PAR_PAGE", 2):
            page = self.liste()
        self.assertEqual(lignes_du_tableau(page), 1)
        self.assertNotContains(page, 'aria-label="Pagination"')


for _nom in LISTES:
    globals()[f"PaginationListe_{_nom}"] = type(f"PaginationListe_{_nom}", (ComportementDeLaPagination, TestCase), {"NOM": _nom})


class ListeVideTests(TestCase):
    def setUp(self):
        self.gerant = User.objects.create_user("gerant-vide", "g@vide.fr", "x")
        Membre.objects.filter(user=self.gerant).update(role=Role.GERANT)
        self.client.force_login(self.gerant)

    def test_an_empty_list_keeps_its_explanatory_empty_state_and_shows_no_pagination(self):
        for nom in ("travaux", "extranet", "prets", "classes", "api", "proprietaires"):
            with self.subTest(nom):
                page = self.client.get(reverse(LISTES[nom][0]))
                self.assertContains(page, "Aucun")
                self.assertNotContains(page, 'aria-label="Pagination"')
