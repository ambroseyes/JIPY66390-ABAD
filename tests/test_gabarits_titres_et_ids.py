"""UX-01 / UX-05 : garde générique sur les pages authentifiées de `comptes/` : un `<title>` ne contient que du texte,
chaque attribut `id` est unique, et la page d'organisation ne rend ses formulaires qu'une fois."""
import re
from collections import Counter

from django.test import Client, TestCase
from django.urls import reverse

from core.models import Role
from tests.test_droit_ecriture import utilisateur

TITRE = re.compile(r"<title>(.*?)</title>", re.DOTALL)
IDENTIFIANT = re.compile(r'<[a-zA-Z][^>]*?\sid="([^"]+)"')
PAGES = ("comptes_organisation", "accounts_mon_compte", "comptes_evolution")


def titre_de(html: str) -> str:
    trouve = TITRE.search(html)
    return trouve.group(1) if trouve else ""


def identifiants_en_double(html: str) -> list[str]:
    return sorted(valeur for valeur, nombre in Counter(IDENTIFIANT.findall(html)).items() if nombre > 1)


class PagesDeComptesTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.client.force_login(utilisateur("gabarits", Role.GERANT))

    def corps(self, nom: str) -> str:
        reponse = self.client.get(reverse(nom))
        self.assertEqual(reponse.status_code, 200, nom)
        return reponse.content.decode()

    def test_every_title_is_plain_text(self):
        for nom in PAGES:
            with self.subTest(nom):
                titre = titre_de(self.corps(nom))
                self.assertTrue(titre.strip(), "titre vide")
                self.assertNotRegex(titre, r"[<>]")

    def test_no_id_attribute_appears_twice_in_a_page(self):
        for nom in PAGES:
            with self.subTest(nom):
                self.assertEqual(identifiants_en_double(self.corps(nom)), [])

    def test_the_organisation_page_renders_each_form_once_and_never_in_the_top_bar(self):
        corps = self.corps("comptes_organisation")
        self.assertEqual(corps.count("<h1"), 1)
        self.assertEqual(corps.count('id="depart"'), 1)
        self.assertEqual(corps.count(f'action="{reverse("comptes_quitter")}"'), 1)
