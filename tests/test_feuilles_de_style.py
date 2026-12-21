"""Phase F : aucune feuille de style orpheline. Une feuille que ni un gabarit, ni un script, ni une autre feuille ne référence est du poids mort
(et, quand deux applications servent le même chemin `css/x.css`, un piège : l'une masque l'autre)."""
import json
import re
from pathlib import Path

from django.conf import settings
from django.contrib.staticfiles import finders
from django.test import SimpleTestCase

RACINE = Path(settings.BASE_DIR)
IGNORES = {".venv", "venv", "node_modules", "staticfiles", ".git", "media", "reports", "docs", "tests", "__pycache__", "htmlcov"}
SOURCES = (".html", ".htm", ".py", ".js", ".css", ".txt", ".json", ".yml", ".yaml", ".md")


def fichiers(suffixes):
    for chemin in RACINE.rglob("*"):
        if chemin.is_file() and chemin.suffix in suffixes and not (set(chemin.relative_to(RACINE).parts) & IGNORES):
            yield chemin


def cite(nom: str, texte: str) -> bool:
    """Vrai si `texte` cite le fichier `nom` : pas au milieu d'un mot ni après un point (`e.style.css` dans un script n'est pas `style.css`)."""
    return re.search(r"(?<![\w.-])" + re.escape(nom), texte) is not None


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
        return [chemin for chemin, texte in self.corpus.items() if chemin != feuille and (cite(logique, texte) or cite(nom, texte))]

    def test_the_scan_sees_the_stylesheets_it_is_meant_to_check(self):
        noms = {chemin_logique(f) for f in self.feuilles}
        self.assertIn("css/serenity.css", noms)
        self.assertGreaterEqual(len(self.feuilles), 5)      # la charte, les feuilles des pages d'accès, les bibliothèques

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


EXTENSIONS_STATIQUES = (".css", ".js", ".png", ".jpg", ".jpeg", ".svg", ".gif", ".webp", ".woff", ".woff2", ".ttf", ".eot", ".otf", ".ico", ".map")


class FichiersStatiquesTests(SimpleTestCase):
    """Phase F3 : chaque fichier statique est servi (aucune copie masquée par une autre application) et référencé (script, image, police)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.statiques = sorted(c for c in fichiers(EXTENSIONS_STATIQUES) if "static" in c.relative_to(RACINE).parts)
        cls.corpus = {chemin: chemin.read_text(errors="ignore") for chemin in fichiers(SOURCES)}

    def servi(self, chemin: Path):
        trouve = finders.find(chemin_logique(chemin))
        return Path(trouve).resolve() if trouve else None

    def test_the_scan_sees_the_static_files_it_is_meant_to_check(self):
        noms = {chemin_logique(c) for c in self.statiques}
        self.assertIn("js/soumission.js", noms)
        self.assertGreater(len(self.statiques), 20)

    def test_no_static_file_is_shadowed_by_the_copy_of_another_application(self):
        """Quand deux applications portent le même chemin (`css/globals.css`), Django ne sert que la première : l'autre est morte,
        et trompe quiconque la modifie en croyant agir."""
        masques = [str(c.relative_to(RACINE)) for c in self.statiques if self.servi(c) != c.resolve()]
        self.assertEqual(masques, [], "copies jamais servies : à supprimer")

    def test_no_script_is_left_without_a_reference(self):
        # Un script se charge par son chemin servi (`js_root/jquery.min.js`) : le nom seul ne suffit pas (`js/jquery.min.js` n'est pas `js_root/jquery.min.js`).
        orphelins = [str(c.relative_to(RACINE)) for c in self.statiques if c.suffix == ".js"
                     and not any(q != c and cite(chemin_logique(c), t) for q, t in self.corpus.items())]
        self.assertEqual(orphelins, [])

    def test_no_image_or_font_is_left_without_a_reference(self):
        # Les pictogrammes de `static/xxl-icons/` se citent par leur identifiant de catalogue (`{% xxl_icon "agence" %}`), jamais par leur nom de fichier :
        # `tests.test_xxl_icons` garantit que chaque identifiant a ses trois variantes. Un fichier de ce dossier hors catalogue reste un orphelin.
        catalogue = {i["id"] for i in json.loads((RACINE / "design" / "xxl-icons" / "catalogue.json").read_text(encoding="utf-8"))}
        actifs = [c for c in self.statiques if c.suffix not in (".css", ".js", ".map")
                  and not (c.parent.parent.name == "xxl-icons" and c.suffix == ".svg" and c.stem in catalogue)]
        orphelins = [str(c.relative_to(RACINE)) for c in actifs if not any(q != c and cite(c.name, t) for q, t in self.corpus.items())]
        self.assertEqual(orphelins, [], "images et polices que rien ne référence")


STATIC_LITTERAL = re.compile(r"""\{%\s*static\s+['"]([^'"{}]+)['"]\s*%\}""")
URL_CSS = re.compile(r"""url\(\s*['"]?([^'")\s]+)['"]?\s*\)""")


class ReferencesStatiquesCasseesTests(SimpleTestCase):
    """Garde de la suppression de fichiers statiques : tout ce que les gabarits et les feuilles servies désignent existe encore."""

    def test_every_literal_static_reference_in_templates_resolves(self):
        cassees = []
        for gabarit in fichiers((".html", ".htm")):
            for chemin in STATIC_LITTERAL.findall(gabarit.read_text(errors="ignore")):
                if not finders.find(chemin):
                    cassees.append(f"{gabarit.relative_to(RACINE)} -> {chemin}")
        self.assertEqual(cassees, [])

    def test_every_local_url_in_served_stylesheets_resolves(self):
        cassees = []
        for feuille in fichiers((".css",)):
            servi = finders.find(chemin_logique(feuille))
            if not servi or Path(servi).resolve() != feuille.resolve():
                continue
            dossier = Path(chemin_logique(feuille)).parent
            for cible in URL_CSS.findall(feuille.read_text(errors="ignore")):
                if cible.startswith(("data:", "http:", "https:", "//", "#")):
                    continue
                relatif = cible.split("?")[0].split("#")[0]
                logique = str((dossier / relatif)) if not relatif.startswith("/") else relatif.lstrip("/")
                logique = str(Path(*[p for p in Path(logique).parts if p != "."]))
                normalise = Path(__import__("os").path.normpath(logique)).as_posix()
                if not finders.find(normalise):
                    cassees.append(f"{feuille.relative_to(RACINE)} -> {cible}")
        self.assertEqual(cassees, [])

