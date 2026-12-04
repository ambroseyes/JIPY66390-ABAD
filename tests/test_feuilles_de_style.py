"""Phase F : aucune feuille de style orpheline. Une feuille que ni un gabarit, ni un script, ni une autre feuille ne référence est du poids mort
(et, quand deux applications servent le même chemin `css/x.css`, un piège : l'une masque l'autre)."""
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

RACINE = Path(settings.BASE_DIR)
IGNORES = {".venv", "venv", "node_modules", "staticfiles", ".git", "media", "reports", "docs", "tests", "__pycache__", "htmlcov"}
SOURCES = (".html", ".htm", ".py", ".js", ".css", ".txt", ".json", ".yml", ".yaml", ".md")


def fichiers(suffixes):
    for chemin in RACINE.rglob("*"):
        if chemin.is_file() and chemin.suffix in suffixes and not (set(chemin.relative_to(RACINE).parts) & IGNORES):
            yield chemin


def chemin_logique(feuille: Path) -> str:
    """Chemin tel que `{% static %}` le sert : ce qui suit le dossier `static` (ex. `css/serenity.css`)."""
    parties = feuille.relative_to(RACINE).parts
    return "/".join(parties[parties.index("static") + 1:]) if "static" in parties else "/".join(parties)


class FeuillesDeStyleTests(SimpleTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.feuilles = sorted(fichiers((".css",)))
        cls.corpus = {chemin: chemin.read_text(errors="ignore") for chemin in fichiers(SOURCES)}

    def references(self, feuille: Path):
        logique, nom = chemin_logique(feuille), feuille.name
        return [chemin for chemin, texte in self.corpus.items() if chemin != feuille and (logique in texte or nom in texte)]

    def test_the_scan_sees_the_stylesheets_it_is_meant_to_check(self):
        noms = {chemin_logique(f) for f in self.feuilles}
        self.assertIn("css/serenity.css", noms)
        self.assertGreater(len(self.feuilles), 10)

    def test_the_main_stylesheet_is_referenced_by_the_base_templates(self):
        reference = {chemin.name for chemin in self.references(RACINE / "static" / "css" / "serenity.css")}
        self.assertTrue({"base_app.html", "base_erreur.html"} <= reference)

    def test_no_stylesheet_is_left_without_a_reference(self):
        orphelines = [str(f.relative_to(RACINE)) for f in self.feuilles if not self.references(f)]
        self.assertEqual(orphelines, [], "feuilles de style que rien ne référence : à supprimer")


class StylesEnLigneTests(SimpleTestCase):
    """Les pages de l'application (celles qui étendent `base_app.html`) se mettent en forme par classes et par jetons, jamais par `style=`."""

    def gabarits_d_application(self):
        return [chemin for chemin in fichiers((".html",)) if 'extends "base_app.html"' in chemin.read_text(errors="ignore")]

    def test_the_scan_finds_the_application_templates(self):
        self.assertGreater(len(self.gabarits_d_application()), 40)

    def test_application_pages_carry_no_inline_style(self):
        avec_style = [str(c.relative_to(RACINE)) for c in self.gabarits_d_application() if 'style="' in c.read_text(errors="ignore")]
        self.assertEqual(avec_style, [])

    def test_the_helper_classes_replacing_them_exist(self):
        css = (RACINE / "static" / "css" / "serenity.css").read_text()
        for classe in (".marge-haut-3", ".marge-haut-4", ".texte-preserve"):
            with self.subTest(classe):
                self.assertIn(classe, css)
