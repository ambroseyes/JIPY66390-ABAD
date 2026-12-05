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


MARQUE_SOMBRE = "@media (prefers-color-scheme: dark)"
FIN_DES_JETONS = "/* FIN DES JETONS */"
# Jetons ajoutés en phase E : texte posé sur un fond de marque (le texte blanc ne convient plus quand le fond de marque s'éclaircit en mode sombre)
REQUIRED_E = ["sur-primaire", "sur-danger", "entete", "sur-entete", "entete-survol", "bandeau-fond", "bandeau-texte",
              # V2 : surface légèrement teintée, teinte de sélection, texte discret, bordure de champ (≥ 3:1, plus forte que la bordure de carte)
              "surface-douce", "teinte", "discret", "bordure-champ"]
PAIRES_DE_TEXTE = [
    ("texte", "fond"), ("texte", "surface"), ("texte-secondaire", "fond"), ("texte-secondaire", "surface"),
    ("primaire", "fond"), ("primaire", "surface"), ("accent", "fond"), ("accent", "surface"),
    ("succes", "surface"), ("alerte", "surface"), ("danger", "surface"), ("info", "surface"),
    ("succes", "fond"), ("alerte", "fond"), ("danger", "fond"),
    # seconde barre de navigation (primaire sur surface, survol sur fond), titres de section et liens au survol
    ("primaire-survol", "surface"), ("primaire-survol", "fond"),
    # boutons pleins (texte sur primaire, sur primaire au survol, sur danger), en-tête (texte sur fond d'en-tête, au survol), marque et bouton de recherche (fond d'en-tête sur clair)
    ("sur-primaire", "primaire"), ("sur-primaire", "primaire-survol"), ("sur-danger", "danger"),
    ("sur-entete", "entete"), ("sur-entete", "entete-survol"), ("entete", "sur-entete"), ("entete-survol", "sur-entete"),
    # bandeau de démonstration
    ("bandeau-texte", "bandeau-fond"),
    # V2 : surfaces teintées, texte discret (aides, métadonnées), sélection
    ("texte", "surface-douce"), ("texte-secondaire", "surface-douce"), ("discret", "surface"), ("discret", "fond"), ("discret", "surface-douce"),
    ("primaire", "teinte"), ("primaire", "surface-douce"),
]


def lire_les_palettes(css):
    """(palette claire, palette sombre) : la sombre est la claire surchargée par le bloc `prefers-color-scheme: dark`."""
    jetons = css.split(FIN_DES_JETONS, 1)[0]
    clair, _, sombre = jetons.partition(MARQUE_SOMBRE)
    lire = lambda texte: dict(re.findall(r"--couleur-([a-z-]+)\s*:\s*(#[0-9a-fA-F]{6})\s*;", texte))
    palette_claire = lire(clair)
    return palette_claire, {**palette_claire, **lire(sombre)}


class DesignTokenTests(SimpleTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.clair, cls.sombre = lire_les_palettes(TOKENS.read_text())
        cls.palettes = {"clair": cls.clair, "sombre": cls.sombre}
        cls.tokens = cls.clair

    def test_every_required_token_is_defined_in_the_light_palette(self):
        self.assertEqual([t for t in REQUIRED + REQUIRED_E if t not in self.clair], [])

    def test_text_pairs_reach_aa_in_both_palettes(self):
        for nom, palette in self.palettes.items():
            for fg, bg in PAIRES_DE_TEXTE:
                with self.subTest(palette=nom, couple=f"{fg} sur {bg}"):
                    self.assertGreaterEqual(contrast(palette[fg], palette[bg]), AA_TEXT)

    def test_focus_ring_is_visible_on_every_background_in_both_palettes(self):
        for nom, palette in self.palettes.items():
            for fond in ("fond", "surface", "entete"):
                focus = palette["sur-entete"] if fond == "entete" else palette["focus"]   # sur l'en-tête, l'anneau est clair
                with self.subTest(palette=nom, fond=fond):
                    self.assertGreaterEqual(contrast(focus, palette[fond]), AA_UI)

    def test_the_field_border_reaches_the_non_text_contrast_on_every_surface_in_both_palettes(self):
        """WCAG 1.4.11 : le contour qui sert à reconnaître un champ atteint 3:1 sur chaque surface où un champ peut se trouver. La bordure de carte et les
        séparateurs restent discrets (la maquette V2 utilisait cette bordure claire pour les champs : 1,25:1, insuffisant)."""
        for nom, palette in self.palettes.items():
            for surface in ("fond", "surface", "surface-douce"):
                with self.subTest(palette=nom, surface=surface):
                    self.assertGreaterEqual(contrast(palette["bordure-champ"], palette[surface]), AA_UI)
            with self.subTest(palette=nom, jeton="bordure de carte"):
                self.assertGreater(contrast(palette["bordure"], palette["surface"]), 1.15)
                self.assertLess(contrast(palette["bordure"], palette["surface"]), AA_UI)           # volontairement discrète : ce n'est pas un contour de champ

    def test_the_dark_palette_really_differs_and_overrides_only_known_tokens(self):
        surcharges = {k for k in self.sombre if self.sombre[k] != self.clair[k]}
        self.assertIn("fond", surcharges)
        self.assertIn("texte", surcharges)
        self.assertLess(luminance(self.sombre["fond"]), 0.1)
        self.assertGreater(luminance(self.sombre["texte"]), 0.6)

    def test_the_light_palette_is_the_v2_palette(self):
        """Direction « UI Premium V2 » : émeraude pour les actions, forêt pour l'en-tête, surfaces blanches sur fond blanc cassé, texte vert très sombre."""
        attendu = {"primaire": "#14694A", "primaire-survol": "#0C5037", "entete": "#123E2D", "fond": "#F7F9F8", "surface": "#FFFFFF",
                   "texte": "#172520", "texte-secondaire": "#52635B", "teinte": "#E5F3EB", "surface-douce": "#F1F5F2", "sur-primaire": "#FFFFFF"}
        self.assertEqual({k: self.clair[k].upper() for k in attendu}, attendu)

    def test_the_dark_palette_is_the_v2_dark_palette_not_an_inversion_of_the_light_one(self):
        attendu = {"fond": "#101915", "surface": "#17231D", "texte": "#EEF5EF", "primaire": "#8BD5AC", "surface-douce": "#202F27", "teinte": "#213B2C"}
        self.assertEqual({k: self.sombre[k].upper() for k in attendu}, attendu)

    def test_the_spacing_radius_and_motion_scales_exist(self):
        css = TOKENS.read_text().split(FIN_DES_JETONS, 1)[0]
        for jeton in ("--espace-7: 2.5rem", "--espace-8: 3rem", "--espace-9: 4rem", "--rayon-champ: 0.5625rem", "--rayon: 1rem",
                      "--duree-courte: 120ms", "--duree: 200ms"):
            with self.subTest(jeton):
                self.assertIn(jeton, css)

    def test_no_colour_literals_outside_the_token_block(self):
        css = TOKENS.read_text()
        after_tokens = css.split(FIN_DES_JETONS, 1)[-1]
        self.assertEqual(re.findall(r"#[0-9a-fA-F]{3,8}\b|rgba?\(", after_tokens), [],
                         "les couleurs doivent passer par des variables")

    def test_the_dark_block_sits_inside_the_token_block(self):
        css = TOKENS.read_text()
        self.assertIn(MARQUE_SOMBRE, css.split(FIN_DES_JETONS, 1)[0])

    def test_the_page_asks_for_both_colour_schemes(self):
        self.assertRegex(TOKENS.read_text().split(FIN_DES_JETONS, 1)[0], r"color-scheme:\s*light dark")
