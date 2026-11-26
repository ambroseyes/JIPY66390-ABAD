"""Les couleurs des pages d'accès respectent le contraste AA (4,5:1 pour le texte courant, WCAG 2.1).

La palette vient de l'ancien site, dont plusieurs paires étaient sous le seuil (texte blanc sur la barre verte à 2,7:1, gris à 3,5:1…).
On lit les variables CSS réelles et on calcule le rapport de chaque paire texte / fond utilisée par les pages.
"""
import re
from pathlib import Path

from django.test import SimpleTestCase

CSS = Path(__file__).resolve().parent.parent / "accounts" / "static" / "css" / "xxl-ancien.css"
SEUIL_TEXTE_COURANT = 4.5
BLANC = "#ffffff"
# (description, variable ou valeur du texte, variable ou valeur du fond) : les paires réellement utilisées par xxl-ancien.css
PAIRES = (
    ("liens du bandeau : blanc sur la barre verte", BLANC, "--xi-vert-barre"),
    ("nom de marque : vert de la barre sur blanc", "--xi-vert-barre", BLANC),
    ("droits d'auteur du pied : vert sur le fond du pied", "--xi-vert-droits", "--xi-menthe-pied"),
    ("mention d'essai et lien d'oubli : gris sur blanc", "--xi-gris", BLANC),
    ("titres et aides : vert titre sur blanc", "--xi-vert-titre", BLANC),
    ("bouton principal : blanc sur le vert profond", BLANC, "--xi-vert-profond"),
    ("bouton rouge : rouge sur blanc", "--xi-rouge", BLANC),
    ("texte courant sur le fond menthe", "--xi-texte", "--xi-menthe"),
    ("texte du bloc logo : vert profond sur son fond clair", "--xi-vert-profond", "--xi-fond-logo"),
    ("message d'erreur de champ : rouge sombre sur blanc", "--xi-erreur", BLANC),
)


def variables():
    bloc = re.search(r":root\s*\{(.*?)\}", CSS.read_text(encoding="utf-8"), re.S).group(1)
    return dict(re.findall(r"(--[\w-]+)\s*:\s*(#[0-9a-fA-F]{6})\s*;", bloc))


def luminance(hexa):
    canaux = [int(hexa[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    lineaire = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in canaux]
    return 0.2126 * lineaire[0] + 0.7152 * lineaire[1] + 0.0722 * lineaire[2]


def rapport(a, b):
    clair, fonce = sorted((luminance(a), luminance(b)), reverse=True)
    return (clair + 0.05) / (fonce + 0.05)


def couleur(valeur, palette):
    return palette[valeur] if valeur.startswith("--") else valeur


class ContrasteTests(SimpleTestCase):
    def test_the_palette_declares_every_color_the_pairs_need(self):
        palette = variables()
        for _, texte, fond in PAIRES:
            for valeur in (texte, fond):
                if valeur.startswith("--"):
                    self.assertIn(valeur, palette)

    def test_every_text_and_background_pair_reaches_the_aa_threshold(self):
        palette = variables()
        for description, texte, fond in PAIRES:
            with self.subTest(paire=description):
                self.assertGreaterEqual(rapport(couleur(texte, palette), couleur(fond, palette)), SEUIL_TEXTE_COURANT)

    def test_the_contrast_function_matches_known_reference_values(self):
        self.assertAlmostEqual(rapport("#000000", "#ffffff"), 21.0, places=1)
        self.assertAlmostEqual(rapport("#ffffff", "#ffffff"), 1.0, places=2)
        self.assertAlmostEqual(rapport("#777777", "#ffffff"), 4.48, places=1)    # valeur publiée : #777 sur blanc

    def test_the_text_colors_come_from_the_variables_so_the_test_reflects_reality(self):
        css = CSS.read_text(encoding="utf-8")
        declarations = re.findall(r"(?<![-\w])color\s*:\s*([^;]+);", css)
        self.assertGreater(len(declarations), 8)
        for valeur in declarations:
            with self.subTest(valeur=valeur.strip()):
                self.assertRegex(valeur.strip(), r"^(var\(--xi-[\w-]+\)|#fff|#000|inherit)$")
