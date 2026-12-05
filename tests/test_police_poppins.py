"""Les pages d'accès (identité « xi ») annoncent la police Poppins : elle doit être servie par l'application, pas appelée chez un tiers
(aucune requête externe : pas de suivi, pas de panne si le tiers est injoignable) ni absente (repli silencieux sur la police du système)."""
import re
from pathlib import Path

from django.conf import settings
from django.contrib.staticfiles import finders
from django.test import SimpleTestCase

FEUILLE = Path(settings.BASE_DIR) / "accounts" / "static" / "css" / "xxl-ancien.css"
POLICES = Path(settings.BASE_DIR) / "accounts" / "static" / "fonts"
GRAISSES_UTILISEES = ("400", "500", "600", "700")
BLOC = re.compile(r"@font-face\s*\{([^}]*)\}", re.S)


def blocs_poppins():
    return [b for b in BLOC.findall(FEUILLE.read_text()) if re.search(r"font-family:\s*['\"]?Poppins", b)]


class PoliceHebergeeTests(SimpleTestCase):
    def test_every_weight_the_identity_uses_is_declared(self):
        declarees = {re.search(r"font-weight:\s*(\d+)", b).group(1) for b in blocs_poppins()}
        utilisees = set(re.findall(r"font-weight:\s*(\d{3})", FEUILLE.read_text())) - {"900"}
        self.assertEqual(sorted(utilisees - declarees), [], "graisses utilisées mais non déclarées")
        self.assertEqual(sorted(declarees), sorted(GRAISSES_UTILISEES))

    def test_each_face_points_to_a_local_woff2_file_that_exists_and_is_valid(self):
        self.assertTrue(blocs_poppins())
        for bloc in blocs_poppins():
            with self.subTest(bloc.strip()[:60]):
                source = re.search(r"url\(\s*['\"]?([^'\")\s]+)['\"]?\s*\)\s*format\(\s*['\"]woff2['\"]\s*\)", bloc)
                self.assertIsNotNone(source, "une source woff2 locale est attendue")
                self.assertFalse(source.group(1).startswith(("http:", "https:", "//")), "aucune adresse externe")
                logique = "fonts/" + source.group(1).rsplit("/", 1)[-1]
                chemin = finders.find(logique)
                self.assertTrue(chemin, f"{logique} introuvable")
                self.assertEqual(Path(chemin).read_bytes()[:4], b"wOF2")        # signature d'un fichier woff2

    def test_every_face_swaps_instead_of_hiding_the_text_while_loading(self):
        self.assertTrue(blocs_poppins())
        for bloc in blocs_poppins():
            self.assertRegex(bloc, r"font-display:\s*swap")

    def test_the_font_stack_keeps_a_system_fallback(self):
        pile = re.search(r"font-family:\s*'Poppins',([^;]*);", FEUILLE.read_text())      # la pile d'une règle, pas la déclaration d'un @font-face
        self.assertIsNotNone(pile)
        self.assertIn("sans-serif", pile.group(1))

    def test_the_stylesheet_calls_no_third_party_host(self):
        self.assertEqual(re.findall(r"https?://[^\s)'\"]+", FEUILLE.read_text()), [])

    def test_the_font_licence_travels_with_the_files(self):
        licence = POLICES / "OFL-Poppins.txt"
        self.assertTrue(licence.exists())
        self.assertIn("SIL OPEN FONT LICENSE", licence.read_text().upper())
