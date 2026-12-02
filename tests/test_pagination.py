"""D-PERF-1 : les listes principales sont paginées. Un numéro de page erroné n'est jamais une erreur (page 1 ou dernière page), le nombre de lignes
affichées est borné, et le nombre de requêtes ne grandit pas avec le volume."""
from django.db import connection
from django.test import RequestFactory, SimpleTestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from core.pagination import LIGNES_PAR_PAGE, paginer
from tests.support_graphe import BaseGraphe


class PaginerTests(SimpleTestCase):
    def page(self, numero, total=120):
        requete = RequestFactory().get("/", {} if numero is None else {"page": numero})
        return paginer(requete, list(range(total)))

    def test_a_page_holds_at_most_the_page_size_and_follows_the_requested_number(self):
        self.assertEqual(len(self.page(None)), LIGNES_PAR_PAGE)
        self.assertEqual(list(self.page(2))[0], LIGNES_PAR_PAGE)

    def test_a_wrong_page_number_is_never_an_error(self):
        for mauvais in ("abc", "-3", "0", "", "1e9", "9" * 40):
            with self.subTest(mauvais):
                page = self.page(mauvais)
                self.assertTrue(1 <= page.number <= page.paginator.num_pages)
        self.assertEqual(self.page("999").number, self.page("999").paginator.num_pages)      # au-delà : la dernière page

    def test_an_empty_list_is_one_empty_page(self):
        page = self.page(None, total=0)
        self.assertEqual((len(page), page.number, page.paginator.num_pages), (0, 1, 1))


class ListesPagineesTests(BaseGraphe):
    def setUp(self):
        super().setUp()
        for i in range(LIGNES_PAR_PAGE + 5):
            self.locataire(name=f"Locataire {i:03d}")
        self.client.force_login(self.moi)

    def test_the_tenant_list_shows_one_page_then_the_rest_and_never_fails_on_a_bad_page(self):
        premiere = self.client.get(reverse("liste_locataires"))
        self.assertContains(premiere, "Locataire 000")
        self.assertNotContains(premiere, f"Locataire {LIGNES_PAR_PAGE:03d}")
        seconde = self.client.get(reverse("liste_locataires"), {"page": 2})
        self.assertContains(seconde, f"Locataire {LIGNES_PAR_PAGE:03d}")
        self.assertNotContains(seconde, "Locataire 000")
        for mauvais in ("abc", "999", "-1"):
            self.assertEqual(self.client.get(reverse("liste_locataires"), {"page": mauvais}).status_code, 200)

    def test_the_pagination_links_are_present_only_when_there_is_more_than_one_page(self):
        self.assertContains(self.client.get(reverse("liste_locataires")), "page=2")
        self.client.force_login(self.etranger)
        self.assertNotContains(self.client.get(reverse("liste_locataires")), "page=2")

    def test_the_query_count_does_not_grow_with_the_number_of_rows(self):
        with CaptureQueriesContext(connection) as petite:
            self.client.get(reverse("liste_locataires"))
        for i in range(LIGNES_PAR_PAGE):
            self.locataire(name=f"Autre {i:03d}")
        with CaptureQueriesContext(connection) as grande:
            self.client.get(reverse("liste_locataires"))
        self.assertEqual(len(grande), len(petite))

    def test_every_paginated_list_answers_200_with_a_bad_page(self):
        for nom in ("liste_baux", "liste_relances", "list_docGD"):
            with self.subTest(nom):
                self.assertEqual(self.client.get(reverse(nom), {"page": "abc"}).status_code, 200)
