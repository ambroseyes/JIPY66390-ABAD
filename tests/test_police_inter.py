"""La typographie « UI Premium V2 » est Inter, SERVIE par l'application (aucun appel à un tiers : pas de suivi, pas de panne si le tiers est injoignable),
avec un repli sur la police du système le temps du chargement (`font-display: swap`) et si le fichier manque."""
import re
from pathlib import Path

from django.conf import settings
from django.contrib.staticfiles import finders
from django.test import SimpleTestCase

CSS = Path(settings.BASE_DIR) / "static" / "css" / "serenity.css"
LICENCE = Path(settings.BASE_DIR) / "static" / "fonts" / "OFL-Inter.txt"


def blocs_inter():
    return [b for b in re.findall(r"@font-face\s*\{([^}]*)\}", CSS.read_text()) if re.search(r"font-family:\s*['\"]?Inter['\"]?\s*;", b)]      # « Inter », pas « Inter Repli »


class PoliceInterTests(SimpleTestCase):
    def test_inter_is_declared_with_a_local_woff2_variable_font_covering_the_weights_in_use(self):
        blocs = blocs_inter()
        self.assertTrue(blocs)
        for bloc in blocs:
            with self.subTest(bloc.strip()[:50]):
                self.assertRegex(bloc, r"font-weight:\s*400\s+700")                       # police variable : 400 à 700
                self.assertRegex(bloc, r"font-display:\s*swap")
                source = re.search(r"url\(\s*['\"]?([^'\")\s]+)['\"]?\s*\)\s*format\(\s*['\"]woff2['\"]\s*\)", bloc)
                self.assertIsNotNone(source)
                self.assertFalse(source.group(1).startswith(("http:", "https:", "//")), "aucune adresse externe")
                chemin = finders.find("fonts/" + source.group(1).rsplit("/", 1)[-1])
                self.assertTrue(chemin)
                self.assertEqual(Path(chemin).read_bytes()[:4], b"wOF2")

    def test_the_font_stack_starts_with_inter_and_keeps_system_fallbacks(self):
        pile = re.search(r"--police:\s*([^;]+);", CSS.read_text())
        self.assertIsNotNone(pile)
        self.assertTrue(pile.group(1).strip().startswith("Inter"))
        self.assertIn("sans-serif", pile.group(1))
        self.assertIn("Segoe UI", pile.group(1))

    def test_the_body_uses_the_font_token(self):
        corps = re.search(r"^body\s*\{([^}]*)\}", CSS.read_text(), re.M)
        self.assertIsNotNone(corps)
        self.assertIn("font-family: var(--police)", corps.group(1))

    def test_the_licence_travels_with_the_font(self):
        self.assertTrue(LICENCE.exists())
        self.assertIn("SIL OPEN FONT LICENSE", LICENCE.read_text().upper())

    def test_the_stylesheet_calls_no_third_party_host(self):
        self.assertEqual(re.findall(r"https?://[^\s)'\"]+", CSS.read_text()), [])

    def test_the_field_uses_the_strong_border_and_a_comfortable_height(self):
        css = re.sub(r"/\*.*?\*/", "", CSS.read_text(), flags=re.S)
        champ = re.search(r"^\.champ\s*\{([^}]*)\}", css, re.M)
        self.assertIsNotNone(champ)
        self.assertIn("var(--couleur-bordure-champ)", champ.group(1))
        self.assertIn("var(--rayon-champ)", champ.group(1))
        self.assertRegex(champ.group(1), r"min-height:\s*(var\(--cible-min\)|2\.8\d*rem|2\.75rem)")


class StabiliteVisuelleDeLaPoliceTests(SimpleTestCase):
    """Le remplacement de la police de repli par Inter ne doit pas déplacer la page (mesuré : CLS 0 → 0,05–0,40 sans ces mesures ; cible ≤ 0,1)."""

    def test_a_metric_adjusted_fallback_face_exists_and_comes_right_after_inter_in_the_stack(self):
        css = CSS.read_text()
        blocs = [b for b in re.findall(r"@font-face\s*\{([^}]*)\}", css) if "Inter Repli" in b]
        self.assertEqual(len(blocs), 2, "une face pour les graisses courantes, une pour les graisses fortes")
        self.assertEqual({re.search(r"font-weight:\s*(\d+ \d+)", b).group(1) for b in blocs}, {"400 500", "600 700"})
        for bloc in blocs:
            for propriete in ("size-adjust", "ascent-override", "descent-override"):
                self.assertIn(propriete, bloc)
            self.assertRegex(bloc, r"src:\s*local\(")                                    # une police du système : aucun téléchargement
        gras = next(b for b in blocs if "600 700" in b)
        self.assertRegex(gras, r"local\(['\"]?Arial Bold")                                 # un vrai gras, pas un gras synthétisé
        pile = re.search(r"--police:\s*([^;]+);", css).group(1)
        self.assertRegex(pile, r"^\s*Inter\s*,\s*['\"]?Inter Repli['\"]?\s*,")

    def test_every_base_template_preloads_the_font_before_the_stylesheet(self):
        racine = Path(settings.BASE_DIR)
        # Les pages d'accès (`base_accounts.html`, feuille « xi » et Poppins) rejoindront Sérénité au lot L3 : elles n'utilisent pas encore Inter.
        for gabarit in ("templates/base_app.html", "templates/base_erreur.html"):
            with self.subTest(gabarit):
                html = (racine / gabarit).read_text()
                precharge = re.search(r"<link rel=\"preload\"[^>]*inter-latin-variable\.woff2[^>]*>", html)
                self.assertIsNotNone(precharge)
                self.assertIn('as="font"', precharge.group(0))
                self.assertIn('type="font/woff2"', precharge.group(0))
                self.assertIn("crossorigin", precharge.group(0))                         # obligatoire pour une police, même du même domaine
                self.assertLess(html.index(precharge.group(0)), html.index("serenity.css"))

