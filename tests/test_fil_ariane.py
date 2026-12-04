"""Phase C, lot C3 : fil d'Ariane et navigation locale en composants uniques (balises `composants`)."""
import re

from django.template import Context, TemplateSyntaxError, engines
from django.test import SimpleTestCase
from django.urls import NoReverseMatch, reverse

from core.navigation import NAVIGATIONS_LOCALES
from tests.ui_migration import RACINE

ACCUEIL = reverse("index_annones")


def rendre(source: str, **contexte) -> str:
    return engines["django"].from_string("{% load composants %}" + source).render(contexte)


class FilArianeTests(SimpleTestCase):
    def test_it_always_starts_with_the_home_link_and_ends_with_the_current_page(self):
        html = rendre("{% fil_ariane %}Mon compte{% endfil_ariane %}")
        self.assertEqual(html, f'<nav class="fil" aria-label="Fil d\'Ariane"><ol><li><a class="lien-seul" href="{ACCUEIL}">Accueil</a></li><li aria-current="page">Mon compte</li></ol></nav>')

    def test_only_the_current_page_is_marked_and_the_links_are_not(self):
        html = rendre('{% fil_ariane etape1="Prêts" url1="list_prets" %}Ajouter{% endfil_ariane %}')
        self.assertEqual(html.count('aria-current="page"'), 1)
        self.assertEqual(len(re.findall(r'<li><a ', html)), 2)

    def test_steps_are_links_in_order_between_home_and_the_current_page(self):
        html = rendre('{% fil_ariane etape1="Prêts" url1="list_prets" etape2="Échéances" url2="index_md_finance" %}Ajouter{% endfil_ariane %}')
        liens = re.findall(r'<a class="lien-seul" href="([^"]+)">([^<]+)</a>', html)
        self.assertEqual(liens, [(ACCUEIL, "Accueil"), (reverse("list_prets"), "Prêts"), (reverse("index_md_finance"), "Échéances")])
        self.assertTrue(html.endswith('<li aria-current="page">Ajouter</li></ol></nav>'))

    def test_a_step_can_take_one_url_argument_and_a_variable_url_name(self):
        html = rendre('{% fil_ariane etape1="Échéances" url1="list_echeances" arg1=pk etape2="Retour" url2=nom_url %}X{% endfil_ariane %}', pk=7, nom_url="list_prets")
        self.assertIn(f'href="{reverse("list_echeances", args=[7])}">Échéances</a>', html)
        self.assertIn(f'href="{reverse("list_prets")}">Retour</a>', html)

    def test_the_current_page_accepts_any_content_and_escapes_variables(self):
        html = rendre("{% fil_ariane %}Prêt {{ code }}{% endfil_ariane %}", code="<b>&")
        self.assertIn('<li aria-current="page">Prêt &lt;b&gt;&amp;</li>', html)

    def test_a_literal_apostrophe_is_not_escaped(self):
        self.assertIn("<li aria-current=\"page\">Détail d'un prêt</li>", rendre("{% fil_ariane %}Détail d'un prêt{% endfil_ariane %}"))

    def test_a_step_label_is_escaped_when_it_comes_from_a_variable(self):
        html = rendre('{% fil_ariane etape1=libelle url1="list_prets" %}X{% endfil_ariane %}', libelle="A & B")
        self.assertIn(">A &amp; B</a>", html)

    def test_a_malformed_call_is_refused_when_the_template_is_compiled(self):
        for source in ('{% fil_ariane etape1="Prêts" %}X{% endfil_ariane %}', '{% fil_ariane url1="list_prets" %}X{% endfil_ariane %}',
                       '{% fil_ariane etape2="B" url2="list_prets" %}X{% endfil_ariane %}', '{% fil_ariane inconnu="B" %}X{% endfil_ariane %}',
                       '{% fil_ariane "Prêts" %}X{% endfil_ariane %}'):
            with self.subTest(source):
                with self.assertRaises(TemplateSyntaxError):
                    rendre(source)

    def test_an_unknown_url_name_fails_loudly_like_the_url_tag(self):
        with self.assertRaises(NoReverseMatch):
            rendre('{% fil_ariane etape1="X" url1="n_existe_pas" %}Y{% endfil_ariane %}')


class NavigationLocaleTests(SimpleTestCase):
    def test_it_is_a_labelled_navigation_with_one_link_per_entry(self):
        html = rendre('{% navigation_locale "comptabilite" %}')
        self.assertIn('<nav class="nav-locale" aria-label="Comptabilité : écrans"><ul>', html)
        self.assertEqual(len(re.findall(r"<li><a", html)), len(NAVIGATIONS_LOCALES["comptabilite"].entrees))

    def test_the_current_screen_is_marked(self):
        html = rendre('{% navigation_locale "extranet" ecran="inscriptions" %}')
        self.assertEqual(html.count('aria-current="page"'), 1)
        self.assertRegex(html, r'<a aria-current="page" href="[^"]+">Inscriptions des propriétaires</a>')

    def test_an_unknown_screen_marks_nothing_and_an_unknown_navigation_is_refused(self):
        self.assertNotIn("aria-current", rendre('{% navigation_locale "extranet" ecran="autre" %}'))
        with self.assertRaises(KeyError):
            rendre('{% navigation_locale "n_existe_pas" %}')

    def test_every_declared_entry_points_to_a_route_that_exists(self):
        for cle, navigation in NAVIGATIONS_LOCALES.items():
            for entree in navigation.entrees:
                with self.subTest(f"{cle}/{entree.cle}"):
                    reverse(entree.url_name)

    def test_entries_have_distinct_keys_inside_a_navigation(self):
        for cle, navigation in NAVIGATIONS_LOCALES.items():
            with self.subTest(cle):
                cles = [entree.cle for entree in navigation.entrees]
                self.assertEqual(len(cles), len(set(cles)))


class UniciteDuFilEtDeLaNavigationLocaleTests(SimpleTestCase):
    def gabarits(self):
        exclus = (".venv", "reports", "media", "staticfiles", "node_modules", "composants")
        for fichier in RACINE.rglob("*.html"):
            if not any(partie in exclus for partie in fichier.relative_to(RACINE).parts):
                yield fichier

    def test_no_template_writes_a_breadcrumb_by_hand(self):
        for fichier in self.gabarits():
            with self.subTest(str(fichier.relative_to(RACINE))):
                self.assertNotIn('<nav class="fil"', fichier.read_text(encoding="utf-8"))

    def test_no_template_writes_a_local_navigation_by_hand(self):
        for fichier in self.gabarits():
            with self.subTest(str(fichier.relative_to(RACINE))):
                self.assertNotIn('<nav class="nav-locale"', fichier.read_text(encoding="utf-8"))
