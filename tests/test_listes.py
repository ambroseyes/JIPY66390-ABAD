"""Phase C, lot C4b : tri par colonne et recherche des listes (core/listes.py et balises `composants`)."""
import re

from django.contrib.auth.models import User
from django.template import engines
from django.test import RequestFactory, SimpleTestCase, TestCase

from core.listes import TERME_MAXIMUM, ConfigurationListe, EtatListe, appliquer, lire_etat
from md_cptable.models import FICHE_CLASSE_COMPTABLE, FICHE_COMPTE_COMPTABLE
from tests.factories import make

CONFIGURATION = ConfigurationListe(colonnes={"code": "code", "nom": "designation", "classe": "classe_comptable__designation"},
                                   recherche=("code", "designation"), ordre_par_defaut=("code", "pk"))


def etat(**get) -> EtatListe:
    return lire_etat(RequestFactory().get("/liste/", get), CONFIGURATION)


class LireEtatTests(SimpleTestCase):
    def test_defaults_are_no_sort_ascending_and_no_search(self):
        self.assertEqual(etat(), EtatListe(tri=None, sens="asc", terme=""))

    def test_a_declared_column_and_direction_are_kept(self):
        self.assertEqual(etat(tri="nom", sens="desc"), EtatListe(tri="nom", sens="desc", terme=""))

    def test_an_undeclared_column_is_ignored_so_no_field_name_can_be_injected(self):
        for valeur in ("password", "designation", "user__password", "-code", "code; drop table", ""):
            with self.subTest(valeur):
                self.assertIsNone(etat(tri=valeur).tri)

    def test_any_direction_other_than_desc_is_ascending(self):
        for valeur in ("asc", "DESC", "up", "", "-1"):
            with self.subTest(valeur):
                self.assertEqual(etat(tri="code", sens=valeur).sens, "asc")

    def test_the_search_term_is_trimmed_and_capped(self):
        self.assertEqual(etat(q="  dupont  ").terme, "dupont")
        self.assertEqual(len(etat(q="x" * 500).terme), TERME_MAXIMUM)


class AppliquerTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("listes", "l@listes.fr", "x")
        classe_a, classe_b = make(FICHE_CLASSE_COMPTABLE, cls.user), make(FICHE_CLASSE_COMPTABLE, cls.user)
        FICHE_CLASSE_COMPTABLE.objects.filter(pk=classe_a.pk).update(designation="Zeta")
        FICHE_CLASSE_COMPTABLE.objects.filter(pk=classe_b.pk).update(designation="Alpha")
        for code, designation, classe in (("200", "Banque", classe_a), ("100", "Caisse 100%", classe_b), ("300", "Achats_divers", classe_a)):
            FICHE_COMPTE_COMPTABLE.objects.filter(pk=make(FICHE_COMPTE_COMPTABLE, cls.user, classe_comptable=classe).pk).update(code=code, designation=designation)

    def noms(self, **get):
        requete = RequestFactory().get("/liste/", get)
        return [str(c.code) for c in appliquer(FICHE_COMPTE_COMPTABLE.objects.all(), CONFIGURATION, lire_etat(requete, CONFIGURATION))]

    def test_without_a_sort_the_declared_default_order_applies(self):
        self.assertEqual(self.noms(), ["100", "200", "300"])

    def test_sorting_by_a_column_follows_the_direction_with_a_stable_tie_break(self):
        self.assertEqual(self.noms(tri="code", sens="desc"), ["300", "200", "100"])
        self.assertEqual(self.noms(tri="nom"), ["300", "200", "100"])             # Achats_divers, Banque, Caisse 100%
        self.assertEqual(self.noms(tri="nom", sens="desc"), ["100", "200", "300"])

    def test_sorting_can_follow_a_relation(self):
        premiers = self.noms(tri="classe")
        self.assertEqual(premiers[0], "100")        # classe « Alpha » avant « Zeta »

    def test_the_search_matches_any_declared_field_ignoring_case(self):
        self.assertEqual(self.noms(q="banque"), ["200"])
        self.assertEqual(self.noms(q="100"), ["100"])        # dans le code ET dans la désignation de « Caisse 100% »

    def test_percent_and_underscore_are_searched_literally(self):
        self.assertEqual(self.noms(q="%"), ["100"])
        self.assertEqual(self.noms(q="_"), ["300"])

    def test_a_search_with_no_match_returns_nothing_and_never_fails(self):
        self.assertEqual(self.noms(q="introuvable"), [])
        self.assertEqual(self.noms(q="'; DROP TABLE x; --"), [])


class BalisesTests(SimpleTestCase):
    def rendre(self, source, **get):
        requete = RequestFactory().get("/liste/", get)
        contexte = {"request": requete, "etat_liste": lire_etat(requete, CONFIGURATION)}
        return engines["django"].from_string("{% load composants %}" + source).render(contexte)

    def test_the_active_column_header_announces_its_sort_and_offers_the_opposite(self):
        html = self.rendre('{% en_tete_triable "code" "Code" %}', tri="code", sens="asc")
        self.assertIn('aria-sort="ascending"', html)
        self.assertIn("tri=code&amp;sens=desc", html)
        self.assertIn("Code", html)

    def test_another_column_header_has_no_aria_sort_and_sorts_ascending_first(self):
        html = self.rendre('{% en_tete_triable "nom" "Désignation" %}', tri="code", sens="desc")
        self.assertNotIn("aria-sort", html)
        self.assertIn("tri=nom&amp;sens=asc", html)

    def test_a_sort_link_keeps_the_search_and_restarts_at_the_first_page(self):
        html = self.rendre('{% en_tete_triable "nom" "Désignation" %}', q="banque", page="3")
        self.assertIn("q=banque", html)
        self.assertNotIn("page=", html)

    def test_the_search_form_is_a_labelled_search_landmark_that_keeps_the_sort(self):
        html = self.rendre('{% recherche_liste "Rechercher un compte" %}', tri="nom", sens="desc", q="ban")
        self.assertIn('role="search"', html)
        self.assertIn('method="get"', html)
        self.assertIn('<label for="recherche-liste">Rechercher un compte</label>', html)
        self.assertIn('name="tri" value="nom"', html)
        self.assertIn('name="sens" value="desc"', html)
        self.assertIn('value="ban"', html)
        self.assertNotIn('name="page"', html)

    def test_a_search_in_progress_offers_to_clear_it_and_an_idle_one_does_not(self):
        self.assertIn("Effacer la recherche", self.rendre('{% recherche_liste "Rechercher" %}', q="ban"))
        self.assertNotIn("Effacer la recherche", self.rendre('{% recherche_liste "Rechercher" %}'))

    def test_the_clear_link_drops_the_search_and_the_page_but_keeps_the_sort(self):
        html = self.rendre('{% recherche_liste "Rechercher" %}', q="ban", tri="nom", sens="desc", page="2")
        lien = re.search(r'<a class="bouton bouton--secondaire" href="([^"]*)">Effacer la recherche', html).group(1)
        self.assertIn("tri=nom", lien)
        self.assertNotIn("q=", lien)
        self.assertNotIn("page=", lien)

    def test_the_search_term_is_escaped_in_the_form(self):
        html = self.rendre('{% recherche_liste "Rechercher" %}', q='"><script>x</script>')
        self.assertNotIn("<script>", html)

    def test_page_links_keep_every_other_parameter(self):
        html = self.rendre("{% lien_page 4 %}", q="ban", tri="nom", sens="desc", page="2")
        self.assertIn("page=4", html)
        for fragment in ("q=ban", "tri=nom", "sens=desc"):
            self.assertIn(fragment, html)
        self.assertEqual(html.count("page="), 1)
