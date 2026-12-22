"""Garde-fous de la suite E2E navigateur (scripts/e2e) : elle existe, reste hors de la découverte de tests et ne touche qu'une base jetable.

Ce module ne lance AUCUN navigateur ni serveur : il vérifie uniquement le lanceur (fonctions pures)."""
import ast
import importlib.util
import tempfile
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
DOSSIER_E2E = RACINE / "scripts" / "e2e"
LANCEUR = DOSSIER_E2E / "lancer.py"


def charger_lanceur():
    spec = importlib.util.spec_from_file_location("lanceur_e2e_sous_test", LANCEUR)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class LanceurE2ETests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lanceur = charger_lanceur()
        cls.temp = Path(tempfile.mkdtemp(prefix=cls.lanceur.PREFIXE_DOSSIER)).resolve()
        cls.addClassCleanup(lambda: __import__("shutil").rmtree(cls.temp, ignore_errors=True))

    def test_the_launcher_and_its_modules_exist(self):
        for nom in ("lancer.py", "parcours.py", "mesures.py", "rapport.py"):
            self.assertTrue((DOSSIER_E2E / nom).is_file(), nom)

    def test_the_e2e_folder_is_outside_test_discovery(self):
        self.assertFalse(list(DOSSIER_E2E.glob("test*.py")), "un fichier test*.py serait découvert par manage.py test")
        self.assertFalse((DOSSIER_E2E / "__init__.py").exists())
        self.assertFalse((RACINE / "scripts" / "__init__.py").exists())

    def test_the_launcher_does_not_import_playwright_at_import_time(self):
        arbre = ast.parse(LANCEUR.read_text(encoding="utf-8"))
        modules = {(n.module if isinstance(n, ast.ImportFrom) else a.name).split(".")[0]
                   for n in arbre.body if isinstance(n, (ast.Import, ast.ImportFrom)) for a in getattr(n, "names", [n])}
        self.assertNotIn("playwright", modules)

    def test_it_accepts_only_its_own_throwaway_database(self):
        base = self.temp / self.lanceur.NOM_BASE
        self.assertEqual(self.lanceur.verifier_base_temporaire(base), base)

    def test_it_refuses_every_other_database(self):
        refusees = [
            RACINE / "db.sqlite3",
            RACINE / "e2e.sqlite3",
            "db.sqlite3",                                    # relatif
            "/var/lib/xxl/e2e.sqlite3",                      # hors du dossier temporaire
            self.temp / "autre.sqlite3",                     # mauvais nom
            Path(tempfile.gettempdir()) / "e2e.sqlite3",     # pas dans un dossier e2e-xxl-*
            "postgresql://u:p@192.168.88.148:5432/xxl",
            "sqlite:////tmp/e2e-xxl-1/e2e.sqlite3",
            "/srv/192.168.88.148/e2e.sqlite3",
        ]
        for chemin in refusees:
            with self.subTest(chemin=str(chemin)):
                with self.assertRaises(self.lanceur.BaseNonTemporaire):
                    self.lanceur.verifier_base_temporaire(chemin)

    def test_it_refuses_a_temp_database_inside_the_repository(self):
        with self.assertRaises(self.lanceur.BaseNonTemporaire):
            self.lanceur.verifier_base_temporaire(self.temp / self.lanceur.NOM_BASE, racine=self.temp.parent)

    def test_the_server_environment_inherits_no_django_variable(self):
        parent = {"PATH": "/usr/bin", "DJANGO_DATABASE_URL": "postgresql://x:y@192.168.88.148/z", "DJANGO_REDIS_URL": "redis://h", "SECRET": "s"}
        env = self.lanceur.construire_environnement(self.temp, self.temp / self.lanceur.NOM_BASE, 8123, parent)
        self.assertNotIn("DJANGO_DATABASE_URL", env)
        self.assertNotIn("DJANGO_REDIS_URL", env)
        self.assertNotIn("SECRET", env)
        self.assertEqual(env["DJANGO_SQLITE_PATH"], str(self.temp / self.lanceur.NOM_BASE))

    def test_the_environment_builder_rejects_a_non_temporary_database(self):
        with self.assertRaises(self.lanceur.BaseNonTemporaire):
            self.lanceur.construire_environnement(self.temp, RACINE / "db.sqlite3", 8123, {})


if __name__ == "__main__":
    unittest.main()
