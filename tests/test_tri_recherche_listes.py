"""Phase C, lot C4b : chaque liste d'entités se trie par colonne et se recherche, sans jamais élargir ce qui est visible."""
import re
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

# nom : (route, modèle, fabrique d'une ligne, clé de la colonne triée, champ du modèle que cette colonne affiche)
LISTES = {
    "travaux": ("liste_dossier_travaux", FICHE_DOSSIER_TRAVAUX, lambda u: make(FICHE_DOSSIER_TRAVAUX, u), "designation", "designation"),
    "extranet": ("list_extranet", FICHE_EXTRANET, lambda u: make(FICHE_EXTRANET, u), "enseigne", "nom_enseigne"),
    "prets": ("list_prets", FICHE_PRET_IMMOBILIER, lambda u: make(FICHE_PRET_IMMOBILIER, u), "designation", "designation"),
    "classes": ("list_classe_comptable", FICHE_CLASSE_COMPTABLE, lambda u: make(FICHE_CLASSE_COMPTABLE, u), "designation", "designation"),
    "comptes": ("list_cpt_comptable", FICHE_COMPTE_COMPTABLE, lambda u: make(FICHE_COMPTE_COMPTABLE, u), "designation", "designation"),
    "types": ("list_typCpt_comptable", FICHE_TYPE_COMPTABILITE, lambda u: make(FICHE_TYPE_COMPTABILITE, u), "designation", "designation"),
    "journaux": ("list_journalCpt_comptable", FICHE_JOURNAL_COMPTABLE, lambda u: make(FICHE_JOURNAL_COMPTABLE, u), "designation", "designation"),
    "od": ("list_ODCpt_comptable", OPERATION_DIVERSE, lambda u: make(OPERATION_DIVERSE, u), "libelle", "libelle"),
    "api": ("list_APIs", FICHE_PAIEMENT_CARTE_BANCAIRE, lambda u: make(FICHE_PAIEMENT_CARTE_BANCAIRE, u), "cle_public", "cle_public"),
    "mandats": ("liste_mandat", FICHE_PROJET_MANDAT, lambda u: make(FICHE_PROJET_MANDAT, u, is_mandat=True), "numero", "numero_projet_mandat"),
    "projets": ("liste_projet_mandat", FICHE_PROJET_MANDAT, lambda u: make(FICHE_PROJET_MANDAT, u, is_mandat=False), "numero", "numero_projet_mandat"),
    "proprietaires": ("liste_proprietaires", FICHE_PROPRIETAIRE_locat, lambda u: make(FICHE_PROPRIETAIRE_locat, u), "nom", "name"),
    "classeurs": ("list_classGD", FICHE_CLASSEUR, lambda u: make(FICHE_CLASSEUR, u), "nom", "name"),
    "echeances": ("liste_echeances_conformite", EcheanceConformite,
                  lambda u: make(EcheanceConformite, u, statut="a_faire", date_realisation=None, regle=None, point_de_depart=None), "intitule", "intitule"),
}
VALEURS = ("aaa-ligne", "bbb-ligne", "ccc-ligne")


class ComportementTriRecherche:
    NOM = ""

    @classmethod
    def setUpTestData(cls):
        cls.agence = Organisation.objects.create(nom="Agence tri")
        cls.gerant = User.objects.create_user("gerant-tri", "g@tri.fr", "x")
        Membre.objects.filter(user=cls.gerant).update(organisation=cls.agence, role=Role.GERANT)
        cls.autre = User.objects.create_user("autre-tri", "a@tri.fr", "x")

    def setUp(self):
        self.client.force_login(self.gerant)
        self.client.raise_request_exception = False
        self.route, self.modele, self.fabrique, self.cle, self.champ = LISTES[self.NOM]

    def creer(self, proprietaire, valeurs=VALEURS):
        for valeur in valeurs:
            objet = self.fabrique(proprietaire)
            self.modele.objects.filter(pk=objet.pk).update(**{self.champ: valeur})

    def liste(self, **parametres):
        return self.client.get(reverse(self.route), parametres)

    def ordre(self, page) -> list[str]:
        html = page.content.decode()
        return sorted((v for v in VALEURS if v in html), key=html.index)

    def test_sorting_follows_the_column_and_the_direction(self):
        self.creer(self.gerant)
        self.assertEqual(self.ordre(self.liste(tri=self.cle, sens="asc")), list(VALEURS))
        self.assertEqual(self.ordre(self.liste(tri=self.cle, sens="desc")), list(reversed(VALEURS)))

    def test_the_sorted_column_header_announces_its_direction_and_offers_the_opposite(self):
        self.creer(self.gerant)
        croissant = self.liste(tri=self.cle, sens="asc").content.decode()
        self.assertRegex(croissant, r'<th scope="col" aria-sort="ascending"><a class="lien-tri" href="[^"]*tri=%s&amp;sens=desc' % self.cle)
        decroissant = self.liste(tri=self.cle, sens="desc").content.decode()
        self.assertIn('aria-sort="descending"', decroissant)

    def test_an_unknown_sort_or_direction_is_ignored_without_error(self):
        self.creer(self.gerant)
        for parametres in ({"tri": "password"}, {"tri": "user__password", "sens": "desc"}, {"tri": self.cle, "sens": "n'importe quoi"}, {"tri": ""}):
            with self.subTest(parametres):
                page = self.liste(**parametres)
                self.assertEqual(page.status_code, 200)
                self.assertEqual(len(self.ordre(page)), 3)

    def test_the_search_keeps_only_the_matching_rows(self):
        self.creer(self.gerant)
        page = self.liste(q="bbb")
        self.assertEqual(self.ordre(page), ["bbb-ligne"])
        self.assertContains(page, 'class="recherche-liste" role="search"')
        self.assertContains(page, 'value="bbb"')

    def test_a_search_without_result_says_so_instead_of_the_first_use_empty_state(self):
        self.creer(self.gerant)
        for terme in ("zzz", "%", "_"):
            with self.subTest(terme):
                page = self.liste(q=terme)
                self.assertContains(page, "Aucun résultat pour")
                self.assertContains(page, "Effacer la recherche", count=1)        # un seul bouton : celui du formulaire
                self.assertNotContains(page, "pour le moment")
                self.assertEqual(self.ordre(page), [])

    def test_the_search_never_shows_another_agency_rows(self):
        self.creer(self.autre, valeurs=("bbb-autre",))
        self.creer(self.gerant)
        page = self.liste(q="bbb")
        self.assertNotContains(page, "bbb-autre")
        self.assertEqual(self.ordre(page), ["bbb-ligne"])

    def test_the_search_form_only_appears_once_there_is_something_to_search(self):
        self.assertNotContains(self.liste(), 'class="recherche-liste" role="search"')
        self.creer(self.gerant)
        self.assertContains(self.liste(), 'class="recherche-liste" role="search"')

    def test_the_search_form_keeps_the_current_sort(self):
        self.creer(self.gerant)
        page = self.liste(tri=self.cle, sens="desc", q="ligne")
        self.assertContains(page, 'name="tri" value="%s"' % self.cle)
        self.assertContains(page, 'name="sens" value="desc"')

    def test_pagination_links_keep_the_search_and_the_sort(self):
        self.creer(self.gerant, valeurs=("bbb-1", "bbb-2", "bbb-3"))
        with patch("core.pagination.LIGNES_PAR_PAGE", 2):
            html = self.liste(q="bbb", tri=self.cle, sens="desc").content.decode()
        suivante = re.search(r'<a class="lien-seul" href="([^"]+)" rel="next"', html)
        self.assertIsNotNone(suivante)
        for fragment in ("q=bbb", f"tri={self.cle}", "sens=desc", "page=2"):
            self.assertIn(fragment, suivante.group(1))

    def test_a_very_long_search_term_never_fails(self):
        self.creer(self.gerant)
        self.assertEqual(self.liste(q="x" * 5000).status_code, 200)


for _nom in LISTES:
    globals()[f"TriRecherche_{_nom}"] = type(f"TriRecherche_{_nom}", (ComportementTriRecherche, TestCase), {"NOM": _nom})


class CleBancaireJamaisCherchableTests(TestCase):
    def test_the_bank_private_key_can_neither_be_displayed_nor_guessed_by_searching(self):
        gerant = User.objects.create_user("gerant-cle", "g@cle.fr", "x")
        Membre.objects.filter(user=gerant).update(role=Role.GERANT)
        cle = make(FICHE_PAIEMENT_CARTE_BANCAIRE, gerant)
        FICHE_PAIEMENT_CARTE_BANCAIRE.objects.filter(pk=cle.pk).update(cle_public="publique-visible", cle_privee="SECRET-PRIVEE-UNIQUE")
        self.client.force_login(gerant)
        self.assertNotContains(self.client.get(reverse("list_APIs")), "SECRET-PRIVEE-UNIQUE")
        for q in ("SECRET-PRIVEE-UNIQUE", "secret-privee", "PRIVEE"):
            with self.subTest(q):
                page = self.client.get(reverse("list_APIs"), {"q": q})
                self.assertContains(page, "Aucun résultat pour")
                self.assertNotContains(page, "publique-visible")        # aucune ligne ne correspond : la clé privée n'est pas cherchée
        # le terme saisi est répété dans la page (champ et message) : c'est la saisie de l'utilisateur, pas la clé enregistrée
        self.assertContains(self.client.get(reverse("list_APIs"), {"q": "publique"}), "publique-visible")
        self.assertNotContains(self.client.get(reverse("list_APIs"), {"q": "publique"}), "SECRET-PRIVEE-UNIQUE")
