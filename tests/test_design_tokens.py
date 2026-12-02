"""Les couleurs de la charte sont centralisées et respectent le contraste WCAG AA."""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

TOKENS = Path(settings.BASE_DIR) / "static" / "css" / "serenity.css"
REQUIRED = ["primaire", "primaire-survol", "fond", "surface", "texte", "texte-secondaire", "bordure", "accent",
            "succes", "alerte", "danger", "info", "focus", "desactive"]
AA_TEXT = 4.5
AA_UI = 3.0


def luminance(hex_color):
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def contrast(a, b):
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


class DesignTokenTests(SimpleTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.tokens = dict(re.findall(r"--couleur-([a-z-]+)\s*:\s*(#[0-9a-fA-F]{6})\s*;", TOKENS.read_text()))

    def test_every_required_token_is_defined(self):
        self.assertEqual([t for t in REQUIRED if t not in self.tokens], [])

    def test_text_pairs_reach_aa(self):
        t = self.tokens
        pairs = [("texte", "fond"), ("texte", "surface"), ("texte-secondaire", "fond"), ("texte-secondaire", "surface"),
                 ("primaire", "fond"), ("primaire", "surface"), ("accent", "fond"), ("accent", "surface"),
                 ("succes", "surface"), ("alerte", "surface"), ("danger", "surface"), ("info", "surface"),
                 ("succes", "fond"), ("alerte", "fond"), ("danger", "fond"),
                 # bouton de la recherche globale (texte primaire sur blanc) et seconde barre de navigation (primaire sur surface, survol sur fond)
                 ("primaire", "blanc"), ("primaire-survol", "surface"), ("primaire-survol", "fond")]
        for fg, bg in pairs:
            with self.subTest(couple=f"{fg} sur {bg}"):
                self.assertGreaterEqual(contrast(t[fg], t[bg]), AA_TEXT)

    def test_white_text_on_buttons_and_bar_reaches_aa(self):
        for token in ("primaire", "primaire-survol", "danger"):
            with self.subTest(fond=token):
                self.assertGreaterEqual(contrast("#FFFFFF", self.tokens[token]), AA_TEXT)

    def test_focus_ring_is_visible_on_page_backgrounds(self):
        for bg in ("fond", "surface"):
            with self.subTest(fond=bg):
                self.assertGreaterEqual(contrast(self.tokens["focus"], self.tokens[bg]), AA_UI)

    def test_no_colour_literals_outside_the_token_block(self):
        css = TOKENS.read_text()
        after_tokens = css.split("/* FIN DES JETONS */", 1)[-1]
        self.assertEqual(re.findall(r"#[0-9a-fA-F]{3,8}\b", after_tokens), [],
                         "les couleurs doivent passer par des variables")
