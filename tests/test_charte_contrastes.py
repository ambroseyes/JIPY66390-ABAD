"""Charte « Europe » XXL-Lockimmo : les jetons de static/css/serenity.css respectent les seuils WCAG 2.x (texte 4,5:1, composants 3:1) dans les deux thèmes,
le jade ne porte jamais de texte blanc (2,39:1, refusé par la charte p.7) et la typographie reste Inter servie en local.
Étend tests/test_design_tokens.py (mêmes fonctions de lecture et de calcul) : ici, les paires propres à la charte et la typographie."""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

from tests.test_design_tokens import AA_TEXT, AA_UI, TOKENS, contrast, lire_les_palettes

JADE = "#00BE92"
BLANC = "#FFFFFF"
# Paires texte/fond supplémentaires de la charte (les paires historiques restent dans test_design_tokens.PAIRES_DE_TEXTE)
PAIRES_CHARTE = [
    ("info", "fond"), ("info", "surface-douce"), ("succes", "surface-douce"), ("alerte", "surface-douce"), ("danger", "surface-douce"),
    ("danger", "teinte"), ("info", "teinte"), ("texte", "teinte"), ("accent", "surface-douce"),
    ("sur-entete", "entete"), ("sur-primaire", "primaire"), ("sur-danger", "danger"),
]
# Composants (WCAG 1.4.11) : contour de champ, anneau de focus
FONDS_DE_CHAMP = ("fond", "surface", "surface-douce")
FONDS_DE_FOCUS = ("fond", "surface", "surface-douce", "teinte")
# Valeurs de static/xxl/palette.css de la charte (jetons de décor)
MARQUE = {"petrole": "#004961", "jade": "#00BE92", "nuit": "#062536", "menthe": "#20DBAE", "action": "#006B54"}


class ContrastesDeLaCharteTests(SimpleTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.css = TOKENS.read_text()
        clair, sombre = lire_les_palettes(cls.css)
        cls.palettes = {"clair": clair, "sombre": sombre}

    def test_chaque_paire_de_texte_de_la_charte_atteint_aa_dans_les_deux_themes(self):
        for nom, palette in self.palettes.items():
            for fg, bg in PAIRES_CHARTE:
                with self.subTest(theme=nom, paire=f"{fg} sur {bg}"):
                    self.assertGreaterEqual(contrast(palette[fg], palette[bg]), AA_TEXT)

    def test_le_contour_de_champ_atteint_3_pour_1_sur_chaque_fond_dans_les_deux_themes(self):
        for nom, palette in self.palettes.items():
            for fond in FONDS_DE_CHAMP:
                with self.subTest(theme=nom, fond=fond):
                    self.assertGreaterEqual(contrast(palette["bordure-champ"], palette[fond]), AA_UI)

    def test_le_focus_est_visible_a_3_pour_1_sur_chaque_fond_et_sur_l_entete(self):
        for nom, palette in self.palettes.items():
            for fond in FONDS_DE_FOCUS:
                with self.subTest(theme=nom, fond=fond):
                    self.assertGreaterEqual(contrast(palette["focus"], palette[fond]), AA_UI)
            with self.subTest(theme=nom, fond="entete"):
                self.assertGreaterEqual(contrast(palette["sur-entete"], palette["entete"]), AA_UI)

    def test_le_jade_ne_porte_jamais_de_texte_blanc(self):
        self.assertLess(contrast(BLANC, JADE), AA_TEXT)                               # la charte mesure 2,39:1 : refusé
        for nom, palette in self.palettes.items():
            for jeton, valeur in palette.items():
                with self.subTest(theme=nom, jeton=jeton):
                    self.assertNotEqual(valeur.upper(), JADE)                         # le jade reste un jeton de décor --xxl-jade, jamais un fond de texte
        for nom, palette in self.palettes.items():
            self.assertNotEqual(palette["primaire"].upper(), JADE)
            self.assertNotEqual(palette["entete"].upper(), JADE)

    def test_le_texte_de_la_charte_sur_jade_et_menthe_est_lisible(self):
        self.assertGreaterEqual(contrast(MARQUE["nuit"], MARQUE["jade"]), AA_TEXT)    # 6,62:1
        self.assertGreaterEqual(contrast(MARQUE["menthe"], MARQUE["nuit"]), AA_TEXT)  # 8,91:1
        self.assertGreaterEqual(contrast(BLANC, MARQUE["action"]), AA_TEXT)           # 6,50:1

    def test_les_jetons_de_marque_reprennent_les_valeurs_de_la_charte(self):
        trouves = dict(re.findall(r"--xxl-([a-z]+):\s*(#[0-9A-Fa-f]{6})\s*;", self.css))
        self.assertEqual({k: v.upper() for k, v in trouves.items()}, {k: v.upper() for k, v in MARQUE.items()})

    def test_les_roles_cles_suivent_la_charte(self):
        c, s = self.palettes["clair"], self.palettes["sombre"]
        self.assertEqual((c["primaire"].upper(), c["entete"].upper(), c["texte"].upper(), c["fond"].upper()), ("#006B54", "#004961", "#062536", "#EFF5F6"))
        self.assertEqual((c["danger"].upper(), c["alerte"].upper(), c["info"].upper(), c["texte-secondaire"].upper()), ("#AD2739", "#865000", "#1758A0", "#476271"))
        self.assertEqual((s["fond"].upper(), s["surface"].upper(), s["primaire"].upper(), s["sur-primaire"].upper()), ("#062536", "#163D4E", "#20DBAE", "#062536"))


class TypographieDeLaCharteTests(SimpleTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.css = TOKENS.read_text()

    def test_la_pile_commence_par_inter_et_garde_arial_en_secours(self):
        pile = re.search(r"--police:\s*([^;]+);", self.css).group(1)
        self.assertTrue(pile.strip().startswith("Inter"))
        self.assertIn("Arial", pile)
        self.assertIn("sans-serif", pile)

    def test_aucune_police_distante_et_font_display_swap(self):
        self.assertNotRegex(self.css, r"url\(\s*['\"]?(https?:)?//")
        self.assertNotIn("@import", self.css)
        for bloc in re.findall(r"@font-face\s*\{([^}]*)\}", self.css):
            if re.search(r"url\(", bloc):
                self.assertRegex(bloc, r"font-display:\s*swap")

    def test_le_corps_fait_au_moins_16_px(self):
        corps = re.search(r"(?m)^body \{([^}]*)\}", self.css).group(1)
        self.assertRegex(corps, r"font-size:\s*1rem")
        self.assertRegex(self.css, r"html \{ font-size: 100%; \}")

    def test_la_police_variable_couvre_les_graisses_utilisees(self):
        utilisees = {int(g) for g in re.findall(r"font-weight:\s*(\d{3})", self.css.split("/* FIN DES JETONS */", 1)[1])}
        self.assertTrue(utilisees)
        self.assertGreaterEqual(min(utilisees), 400)
        self.assertLessEqual(max(utilisees), 700)
        self.assertTrue((Path(settings.BASE_DIR) / "static" / "fonts" / "inter-latin-variable.woff2").is_file())
