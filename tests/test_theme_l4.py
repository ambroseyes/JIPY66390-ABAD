"""Lot L4 : sélecteur de thème Clair / Sombre / Système.

Le comportement réel (clic, mémorisation, rechargement) a été vérifié dans Chrome ; ces tests gardent ses causes : les deux copies de la palette sombre restent
égales, le script d'initialisation s'exécute avant la feuille, rien ne sort du navigateur, et le contrôle n'apparaît qu'avec le script."""
import re
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from core.models import Membre, Role

RACINE = Path(settings.BASE_DIR)
CSS = (RACINE / "static" / "css" / "serenity.css").read_text()
INIT = (RACINE / "static" / "js" / "coque-init.js").read_text()
THEME = (RACINE / "static" / "js" / "theme.js").read_text()
JETON = re.compile(r"--couleur-[a-z-]+\s*:\s*[^;]+;|--ombre(?:-flottante)?\s*:\s*[^;]+;")


def jetons_du_bloc(debut: str) -> list[str]:
    corps = CSS[CSS.index(debut):]
    corps = corps[:corps.index("\n}\n") + 3] if debut.startswith("@media") else corps[:corps.index("\n}\n")]
    return [re.sub(r"\s+", " ", j) for j in JETON.findall(corps)]


class PalettesTests(SimpleTestCase):
    def test_the_forced_dark_palette_is_identical_to_the_device_dark_palette(self):
        appareil = jetons_du_bloc("@media (prefers-color-scheme: dark)")
        force = jetons_du_bloc(':root[data-theme="dark"] {')
        self.assertGreater(len(appareil), 20)
        self.assertEqual(force, appareil)

    def test_a_forced_light_choice_wins_over_a_dark_device(self):
        self.assertIn(':root:not([data-theme="light"]) {', CSS)                   # le mode sombre de l'appareil ne s'applique pas si « Clair » est choisi
        self.assertIn(':root[data-theme="light"] { color-scheme: light; }', CSS)   # contrôles natifs (champs, défilement) alignés sur le thème
        self.assertRegex(CSS, r':root\[data-theme="dark"\] \{\s*color-scheme: dark;')

    def test_the_segmented_control_marks_the_chosen_option_by_more_than_colour_and_keeps_the_touch_target(self):
        bloc = re.search(r'\.choix-theme__option\[aria-pressed="true"\] \{([^}]*)\}', CSS).group(1)
        self.assertIn("font-weight: 700", bloc)
        self.assertIn("box-shadow: inset", bloc)
        self.assertIn("min-height: var(--cible-min)", re.search(r"\.choix-theme__option \{([^}]*)\}", CSS).group(1))


class ScriptsTests(SimpleTestCase):
    def test_nothing_leaves_the_browser(self):
        for nom, source in (("coque-init.js", INIT), ("theme.js", THEME)):
            with self.subTest(nom):
                self.assertNotRegex(source, r"fetch\(|XMLHttpRequest|sendBeacon|document\.cookie|sessionStorage")

    def test_an_unreadable_storage_never_breaks_the_page(self):
        self.assertRegex(INIT, r"try \{\s*var valeur = localStorage\.getItem[\s\S]*?catch \(erreur\) \{ return \"system\"")
        self.assertRegex(THEME, r"try \{\s*if \(preference === \"system\"\)[\s\S]*?catch \(erreur\)")

    def test_system_stores_nothing_and_only_an_explicit_choice_is_remembered(self):
        self.assertIn('localStorage.removeItem(theme.cle)', THEME)
        self.assertIn('valeur === "light" || valeur === "dark" ? valeur : "system"', INIT)   # toute autre valeur stockée est ignorée

    def test_the_device_is_followed_only_in_system_mode_and_other_tabs_are_followed(self):
        self.assertIn('dataset.themePreference === "system"', THEME)
        self.assertIn('addEventListener("storage"', THEME)

    def test_the_applied_theme_is_always_light_or_dark(self):
        self.assertIn('racine.dataset.theme = sombre ? "dark" : "light"', INIT)
        self.assertIn("racine.dataset.themePreference = choix", INIT)


class MarquageTests(TestCase):
    def setUp(self):
        user = User.objects.create_user("theme", "theme@example.com", "x")
        Membre.objects.filter(user=user).update(role=Role.GERANT)
        self.client.force_login(user)

    def controle(self, html):
        return re.search(r'<div class="choix-theme[^"]*" role="group" aria-label="Apparence" data-theme-choix hidden>(.*?)</div>', html, re.S)

    def test_the_application_offers_the_three_options_hidden_until_the_script_runs(self):
        html = self.client.get(reverse("index_annones")).content.decode()
        controle = self.controle(html)
        self.assertIsNotNone(controle)
        self.assertEqual(re.findall(r'data-theme-valeur="(\w+)"', controle.group(1)), ["light", "dark", "system"])
        self.assertEqual(controle.group(1).count('aria-pressed="true"'), 1)

    def test_the_access_pages_offer_it_too(self):
        self.client.logout()
        self.assertIsNotNone(self.controle(self.client.get(reverse("accounts_login")).content.decode()))

    def test_the_init_script_runs_before_the_stylesheet_and_the_selector_script_is_deferred(self):
        pages = {"application": reverse("index_annones"), "accès": reverse("accounts_login")}
        for nom, url in pages.items():
            with self.subTest(nom):
                if nom == "accès":
                    self.client.logout()
                html = self.client.get(url).content.decode()
                init = html.index("js/coque-init.js")
                self.assertLess(init, html.index("serenity.css"))
                self.assertNotIn("defer", re.search(r'<script src="[^"]*coque-init\.js"[^>]*>', html).group(0))   # bloquant : pas de clignotement
                self.assertRegex(html, r'<script src="[^"]*js/theme\.js" defer></script>')
