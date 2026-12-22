"""TEST-05 (garde informative) : une assertion qui compare l'horloge réelle à une date codée en dur est une bombe à retardement.

Heuristique AST simple : dans UN appel `assert*` / `assert` d'un fichier de tests, on cherche à la fois
- une lecture de l'horloge : `now()`, `today()` (`datetime.now()`, `date.today()`, `timezone.now()`, `timezone.localdate()`…) ;
- une date codée : `date(2026, 1, 1)`, `datetime(...)`, `"2026-01-01"`, `fromisoformat("…")` avec des constantes.

La garde n'échoue que si le nombre de repères AUGMENTE par rapport à `PLAFOND` (valeur mesurée le 2026-12-22) : on ne casse pas la suite pour l'existant,
on empêche seulement d'en ajouter. Quand un repère est corrigé, abaisser `PLAFOND` ; la liste complète se lit avec `repères_horloge_codee()`.
"""
import ast
import re
from pathlib import Path

from django.test import SimpleTestCase

DOSSIER_TESTS = Path(__file__).resolve().parent
LECTURES_HORLOGE = frozenset({"now", "today", "localdate", "localtime", "utcnow"})
CONSTRUCTEURS_DATE = frozenset({"date", "datetime", "fromisoformat"})
DATE_TEXTE = re.compile(r"\b20\d{2}-\d{2}-\d{2}\b")
PLAFOND = 0      # valeur mesurée le 2026-12-22 : aucune assertion (ni aucune fonction de test) ne combine horloge réelle et date codée
FICHIER_COURANT = Path(__file__).name


def _nom_appele(noeud: ast.Call) -> str:
    fonction = noeud.func
    return fonction.attr if isinstance(fonction, ast.Attribute) else getattr(fonction, "id", "")


def _lit_l_horloge(arbre: ast.AST) -> bool:
    return any(isinstance(n, ast.Call) and _nom_appele(n) in LECTURES_HORLOGE for n in ast.walk(arbre))


def _date_codee(arbre: ast.AST) -> bool:
    for n in ast.walk(arbre):
        if isinstance(n, ast.Call) and _nom_appele(n) in CONSTRUCTEURS_DATE and n.args and all(isinstance(a, ast.Constant) for a in n.args):
            return True
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and DATE_TEXTE.search(n.value):
            return True
    return False


def _est_assertion(noeud: ast.AST) -> bool:
    if isinstance(noeud, ast.Assert):
        return True
    return isinstance(noeud, ast.Call) and isinstance(noeud.func, ast.Attribute) and noeud.func.attr.startswith("assert")


def reperes_dans_source(source: str) -> list[int]:
    """Numéros de ligne des assertions qui combinent lecture de l'horloge et date codée (une assertion imbriquée n'est comptée qu'une fois)."""
    arbre, lignes = ast.parse(source), []
    for noeud in ast.walk(arbre):
        if _est_assertion(noeud) and _lit_l_horloge(noeud) and _date_codee(noeud):
            lignes.append(noeud.lineno)
    return sorted(set(lignes))


def repères_horloge_codee() -> list[str]:
    """`fichier:ligne` de chaque repère dans les fichiers de tests (hors ce fichier)."""
    trouves = []
    for chemin in sorted(DOSSIER_TESTS.glob("*.py")):
        if chemin.name == FICHIER_COURANT:
            continue
        trouves += [f"{chemin.name}:{ligne}" for ligne in reperes_dans_source(chemin.read_text(encoding="utf-8"))]
    return trouves


class DetecteurHorlogeTests(SimpleTestCase):
    def test_it_flags_a_clock_read_compared_with_a_hardcoded_date(self):
        source = "def t(self):\n    self.assertEqual(date.today(), date(2026, 1, 1))\n    self.assertLess(timezone.now().isoformat(), '2026-12-01')\n"
        self.assertEqual(reperes_dans_source(source), [2, 3])

    def test_it_ignores_a_clock_read_alone_a_hardcoded_date_alone_and_a_relative_date(self):
        source = ("def t(self):\n    self.assertTrue(date.today())\n    self.assertEqual(x, date(2026, 1, 1))\n"
                  "    self.assertEqual(date.today() - timedelta(days=3), y)\n")
        self.assertEqual(reperes_dans_source(source), [])


class PlafondHorlogeCodeeTests(SimpleTestCase):
    def test_the_number_of_clock_plus_hardcoded_date_assertions_never_grows(self):
        trouves = repères_horloge_codee()
        self.assertLessEqual(len(trouves), PLAFOND, f"nouvelle assertion horloge + date codée (plafond {PLAFOND}) : {trouves}")
