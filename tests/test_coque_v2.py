"""Lot L3 de la refonte V2 : la coque de l'application métier = barre latérale rétractable + barre supérieure contextuelle.

Même contenu de navigation qu'avant (groupes, écrans, permissions : `core/navigation.py`), nouvelle présentation. Rien n'est inventé : les entrées viennent
des modules réels, l'agence et le profil des données réelles de l'utilisateur."""
import re
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import AnonymousUser, User
from django.template import engines
from django.test import RequestFactory, SimpleTestCase, TestCase
from django.urls import reverse

from core.icones import ICONES
from core.models import Membre, Organisation, Role
from core.navigation import GROUPES, UTILITAIRES

RACINE = Path(settings.BASE_DIR)
CSS = (RACINE / "static" / "css" / "serenity.css").read_text()


def sans_commentaires(css):
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def jeton(nom):
    return re.search(r"--%s:\s*([\d.]+)rem" % re.escape(nom), CSS).group(1)


class PageDeLAgence(TestCase):
    def setUp(self):
        self.agence = Organisation.objects.create(nom="Agence <Horizon>")
        self.gerant = User.objects.create_user("camille", "c@x.fr", first_name="Camille", last_name="Martin")
        Membre.objects.filter(user=self.gerant).update(organisation=self.agence, role=Role.GERANT)
        self.collab = User.objects.create_user("lea", "l@x.fr")
        Membre.objects.filter(user=self.collab).update(organisation=self.agence, role=Role.COLLABORATEUR)

    def page(self, user, nom="liste_mandat"):
        self.client.force_login(user)
        return self.client.get(reverse(nom)).content.decode()


class StructureDeLaCoqueTests(PageDeLAgence):
    def test_the_shell_is_a_sidebar_beside_a_workspace_made_of_a_top_bar_the_main_area_and_the_footer(self):
        html = self.page(self.gerant)
        for classe in ('class="coque"', 'class="barre-laterale"', 'class="coque__principal"', 'class="barre-haute"', '<main id="contenu"', 'class="pied-institutionnel"'):
            self.assertIn(classe, html)
        positions = [html.index(m) for m in ('class="barre-laterale"', 'class="barre-haute"', '<main id="contenu"', 'class="pied-institutionnel"')]
        self.assertEqual(positions, sorted(positions))

    def test_the_breadcrumb_lives_in_the_top_bar_not_in_the_content(self):
        html = self.page(self.gerant)
        haute = html[html.index('class="barre-haute"'):html.index('<main id="contenu"')]
        self.assertIn('aria-label="Fil d\'Ariane"', haute)
        self.assertNotIn('aria-label="Fil d\'Ariane"', html[html.index('<main id="contenu"'):])

    def test_the_skip_link_comes_first_and_targets_the_main_area(self):
        html = self.page(self.gerant)
        self.assertLess(html.index("lien-evitement"), html.index('class="coque"'))
        self.assertIn('href="#contenu"', html)

    def test_the_old_horizontal_header_is_gone(self):
        html = self.page(self.gerant)
        for ancien in ('class="entete"', "entete__interieur", "sous-navigation"):
            self.assertNotIn(ancien, html)

    def test_the_current_group_is_marked_and_its_screens_are_nested_under_it(self):
        html = self.page(self.gerant, "liste_mandat")
        menu = html[html.index('aria-label="Navigation principale"'):html.index('class="barre-haute"')]
        self.assertEqual(len(re.findall(r'aria-current="page"', menu)), 2)            # le groupe « Location » et son écran « Mandats »
        self.assertIn('aria-label="Section : Location"', menu)
        self.assertLess(menu.index(">Location<"), menu.index('aria-label="Section : Location"'))
        self.assertLess(menu.index('aria-label="Section : Location"'), menu.index(">Travaux<"))

    def test_every_group_and_utility_has_a_decorative_icon_that_exists(self):
        for entree in (*GROUPES, *UTILITAIRES):
            with self.subTest(entree.cle):
                self.assertIn(entree.icone, ICONES)
        html = self.page(self.gerant)
        self.assertGreaterEqual(html.count('<svg class="xxl-icon xxl-icon--mono'), len(GROUPES) + 2)     # icônes Façades 2.0 (balise xxl_icon)
        self.assertNotRegex(html, r'<svg class="xxl-icon[^>]*(?<!aria-hidden="true") focusable|<svg class="xxl-icon(?![^>]*aria-hidden="true")')

    def test_every_screen_of_a_group_has_an_icon_from_the_catalogue_and_each_menu_link_keeps_its_text(self):
        from core.icones import CATALOGUE
        for groupe in GROUPES:
            for entree in groupe.entrees:
                with self.subTest(entree.cle):
                    self.assertIn(entree.icone, CATALOGUE)
        html = self.page(self.gerant)
        self.assertEqual(html.count('data-infobulle='), len(GROUPES) + len(UTILITAIRES))          # chaque lien du mode compact a son infobulle clavier
        self.assertIn('title="Tableau de bord"', html)

    def test_the_team_entry_is_offered_to_the_manager_only(self):
        self.assertIn(reverse("equipe_membres"), self.page(self.gerant))
        self.assertNotIn(reverse("equipe_membres"), self.page(self.collab))

    def test_the_agency_name_is_shown_escaped_and_comes_from_the_membership(self):
        html = self.page(self.gerant)
        self.assertIn("Agence &lt;Horizon&gt;", html)
        self.assertNotIn("Agence <Horizon>", html)

    def test_the_profile_shortcut_shows_initials_and_names_the_account_for_assistive_technology(self):
        html = self.page(self.gerant)
        self.assertRegex(html, r'<a class="avatar" href="%s"[^>]*aria-label="Mon compte \(Camille Martin\)"[^>]*data-initiales="CM"></a>' % re.escape(reverse("accounts_mon_compte")))
        self.assertRegex(self.page(self.collab), r'<a class="avatar"[^>]*data-initiales="L"></a>')   # repli : l'identifiant ; l'initiale est du décor (CSS), le nom accessible est l'étiquette (WCAG 2.5.3)

    def test_the_global_search_is_in_the_top_bar_and_stays_a_labelled_get_form(self):
        html = self.page(self.gerant)
        haute = html[html.index('class="barre-haute"'):html.index('<main id="contenu"')]
        self.assertIn('role="search"', haute)
        self.assertRegex(haute, r'<label[^>]*for="recherche-globale"')
        self.assertIn('method="get"', haute)

    def test_no_control_is_invented_notifications_and_assistance_do_not_exist_yet(self):
        html = self.page(self.gerant).lower()
        self.assertNotIn("notification", html)

    def test_the_collapse_and_mobile_buttons_are_hidden_until_the_script_runs_and_are_described(self):
        html = self.page(self.gerant)
        for attribut in ("data-coque-reduire", "data-coque-menu", "data-coque-fermer"):
            bouton = re.search(r"<button[^>]*%s[^>]*>" % attribut, html).group(0)
            self.assertIn("hidden", bouton)
            self.assertIn('type="button"', bouton)
            self.assertIn("aria-controls=", bouton)
        self.assertIn('aria-expanded="true"', re.search(r"<button[^>]*data-coque-reduire[^>]*>", html).group(0))
        self.assertIn('aria-expanded="false"', re.search(r"<button[^>]*data-coque-menu[^>]*>", html).group(0))

    def test_an_anonymous_visitor_gets_neither_sidebar_nor_menu_button(self):
        requete = RequestFactory().get("/")
        requete.user = AnonymousUser()
        html = engines["django"].from_string('{% extends "base_app.html" %}{% block content %}x{% endblock %}').render({"request": requete, "user": requete.user})
        self.assertNotIn('class="barre-laterale"', html)
        self.assertNotIn("data-coque-menu", html)
        self.assertIn('<main id="contenu"', html)

    def test_the_brand_is_a_named_link_wrapping_the_xxl_kit_component(self):
        html = self.page(self.gerant)
        self.assertRegex(html, r'<a class="marque marque--xxl"[^>]*aria-label="XXL-LOCKIMMO, accueil"[^>]*>\s*<span class="xxl-brand">')
        self.assertIn("xxl/header-dark.svg", html)


class ScriptsDeLaCoqueTests(SimpleTestCase):
    INIT = RACINE / "static" / "js" / "coque-init.js"
    SCRIPT = RACINE / "static" / "js" / "coque.js"

    def test_the_init_script_blocks_in_the_head_before_the_stylesheet_to_avoid_a_flash(self):
        html = (RACINE / "templates" / "base_app.html").read_text()
        tete = html[:html.index("</head>")]
        self.assertRegex(tete, r"<script src=\"\{% static 'js/coque-init\.js' %\}\"></script>")
        self.assertLess(tete.index("coque-init.js"), tete.index("serenity.css"))
        self.assertNotIn("defer", re.search(r"<script[^>]*coque-init[^>]*>", tete).group(0))
        self.assertRegex(html, r"<script src=\"\{% static 'js/coque\.js' %\}\" defer></script>")

    def test_the_preference_is_stored_in_the_browser_only_and_reading_it_cannot_break_the_page(self):
        for source in (self.INIT.read_text(), self.SCRIPT.read_text()):
            self.assertIn("xxl-ui-barre", source)
            self.assertNotRegex(source, r"fetch\(|XMLHttpRequest|document\.cookie|innerHTML|eval\(")
        self.assertRegex(self.INIT.read_text(), r"try\s*\{")
        self.assertRegex(self.SCRIPT.read_text(), r"try\s*\{")

    def test_the_script_handles_keyboard_focus_and_the_inert_background_of_the_mobile_panel(self):
        source = self.SCRIPT.read_text()
        for attendu in ("Escape", "inert", "focus(", "aria-expanded", "data-menu-ouvert", "data-coque-voile"):
            self.assertIn(attendu, source)


class RegleDeLaCoqueTests(SimpleTestCase):
    def test_the_widths_follow_the_brief_expanded_248_to_264_px_compact_64_to_76_px(self):
        self.assertTrue(15.5 <= float(jeton("largeur-barre")) <= 16.5)
        self.assertTrue(4.0 <= float(jeton("largeur-barre-compacte")) <= 4.75)

    def test_the_compact_mode_only_applies_from_tablet_width_up(self):
        css = sans_commentaires(CSS)
        sortie = re.sub(r"@media[^{]*\{(?:[^{}]|\{[^{}]*\})*\}", "", css)             # hors toute requête de média
        self.assertNotIn('[data-barre="compacte"]', sortie)
        self.assertRegex(css, r"@media \(min-width: 48rem\) \{[^@]*data-barre=\"compacte\"")

    def test_on_small_screens_the_sidebar_becomes_an_off_canvas_panel_only_when_the_script_runs(self):
        css = sans_commentaires(CSS)
        self.assertRegex(css, r"\.js \.barre-laterale \{[^}]*position: fixed")
        self.assertRegex(css, r"\[data-menu-ouvert\] \.barre-laterale \{[^}]*transform: none")
        self.assertRegex(css, r"\.js \.barre-laterale \{[^}]*visibility: hidden")              # fermé : ses liens ne reçoivent plus le focus

    def test_every_link_of_the_menu_and_the_top_bar_keeps_the_minimum_touch_target(self):
        css = sans_commentaires(CSS)
        for selecteur in (r"\.lien-menu", r"\.avatar", r"\.barre-laterale__reduire", r"\.barre-haute__menu"):
            with self.subTest(selecteur):
                blocs = [m.group(1) for m in re.finditer(r"(?m)^%s[^{]*\{([^}]*)\}" % selecteur, css)]
                self.assertTrue(any(re.search(r"(min-)?(height|width): var\(--cible-min\)", bloc) for bloc in blocs), selecteur)

    def test_the_search_field_wraps_to_the_next_line_instead_of_shrinking_below_the_touch_target(self):
        """Mesuré à 768 px dans Chrome (57 pages) : barre latérale déployée, le champ de recherche tombait à 26 px de large. La ligne doit pouvoir passer à la suivante."""
        css = sans_commentaires(CSS)
        self.assertRegex(css, r"\.barre-haute \{[^}]*flex-wrap: wrap")
        self.assertRegex(css, r"\.recherche-globale \{[^}]*min-width: 12rem")
        self.assertRegex(css, r"\.recherche-globale input \{[^}]*min-width: 7rem")

    def test_the_top_bar_does_not_hide_the_focused_element_scroll_padding(self):
        self.assertRegex(sans_commentaires(CSS), r"html \{[^}]*scroll-padding-top")

    def test_the_sidebar_uses_tokens_only(self):
        bloc = CSS[CSS.index("/* Coque"):CSS.index("/* Contenu */")]
        self.assertEqual(re.findall(r"#[0-9a-fA-F]{3,8}\b", bloc), [])


class RepairesAccessiblesTests(TestCase):
    """Constats d'axe (WCAG 2.2 AA) : le menu latéral est un repère nommé, deux recherches ne portent pas le même nom."""

    def test_the_sidebar_is_a_named_landmark_and_the_two_searches_have_different_names(self):
        user = User.objects.create_user("repere", "repere@example.com", "x")
        Membre.objects.filter(user=user).update(role=Role.GERANT)
        self.client.force_login(user)
        html = self.client.get(reverse("liste_locataires")).content.decode()
        self.assertIn('<aside class="barre-laterale" id="barre-laterale" aria-label="Menu latéral">', html)
        noms = re.findall(r'<form class="recherche-[a-z]+" role="search" aria-label="([^"]+)"', html)
        self.assertEqual(len(noms), len(set(noms)))
        self.assertGreaterEqual(len(noms), 1)


class PremierTabTests(SimpleTestCase):
    def test_the_shell_script_never_uses_scroll_into_view_so_the_first_tab_reaches_the_skip_link(self):
        source = (Path(settings.BASE_DIR) / "static" / "js" / "coque.js").read_text()
        self.assertNotIn("scrollIntoView", source)
