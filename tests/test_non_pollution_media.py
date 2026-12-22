"""TEST-06 : après un module qui ÉCRIT des fichiers, `media/` et `private_media/` du dépôt n'ont pas bougé.

Le lanceur de tests (`src/test_runner.py`) redirige `MEDIA_ROOT` et `PRIVATE_MEDIA_ROOT` vers un dossier temporaire. Ici on le PROUVE de bout en bout :
un processus imbriqué exécute des modules qui écrivent de vrais fichiers (fabrique de données, pièces jointes de la GED), et on compare l'instantané
(chemin, taille, date de modification) des deux dossiers du dépôt avant et après. Un témoin vérifie que l'instantané voit bien un fichier ajouté.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

DEPOT = Path(settings.BASE_DIR).resolve()
DOSSIERS_SURVEILLES = ("media", "private_media")
# Modules qui écrivent de vrais fichiers : la fabrique (photo), les pièces jointes de la GED.
MODULES_ECRIVANT_DES_FICHIERS = ("tests.test_media_isolation.FactoryFilesTests", "tests.test_ged")


def instantane(racine: Path) -> dict[str, tuple[int, int]]:
    """{chemin relatif: (taille, date de modification en ns)} de tous les fichiers sous `media/` et `private_media/` ; un dossier absent compte pour vide."""
    vu = {}
    for nom in DOSSIERS_SURVEILLES:
        for chemin in (racine / nom).rglob("*"):
            if chemin.is_file():
                statut = chemin.stat()
                vu[str(chemin.relative_to(racine))] = (statut.st_size, statut.st_mtime_ns)
    return vu


class InstantaneTests(SimpleTestCase):
    def test_the_snapshot_sees_an_added_a_modified_and_a_removed_file(self):
        with tempfile.TemporaryDirectory() as base:
            racine = Path(base)
            (racine / "media").mkdir()
            avant = instantane(racine)
            ajoute = racine / "media" / "a.txt"
            ajoute.write_text("x", encoding="utf-8")
            self.assertNotEqual(instantane(racine), avant)
            apres_ajout = instantane(racine)
            ajoute.write_text("xy", encoding="utf-8")
            self.assertNotEqual(instantane(racine), apres_ajout)
            ajoute.unlink()
            self.assertEqual(instantane(racine), avant)


class NonPollutionTests(SimpleTestCase):
    def test_modules_that_write_files_leave_the_repository_media_folders_untouched(self):
        avant = instantane(DEPOT)
        with tempfile.TemporaryDirectory() as base:
            env = {**os.environ, "DJANGO_DEBUG": "true", "DJANGO_SQLITE_PATH": str(Path(base) / "t.sqlite3")}
            env.pop("DJANGO_DATABASE_URL", None)         # base SQLite jetable : jamais celle de l'exécution en cours
            env.pop("DJANGO_MEDIA_ROOT", None)           # le lanceur doit rediriger même sans réglage d'environnement
            env.pop("DJANGO_PRIVATE_MEDIA_ROOT", None)
            resultat = subprocess.run([sys.executable, "manage.py", "test", *MODULES_ECRIVANT_DES_FICHIERS], cwd=DEPOT, env=env,  # noqa: S603 - arguments internes fixes, sans shell
                                      capture_output=True, text=True, timeout=600, check=False)
        self.assertEqual(resultat.returncode, 0, resultat.stderr[-800:])
        apres = instantane(DEPOT)
        self.assertEqual(sorted(set(apres) ^ set(avant)), [], "fichiers apparus ou disparus dans media/ ou private_media/ du dépôt")
        self.assertEqual({k: v for k, v in apres.items() if avant.get(k) != v}, {}, "fichiers modifiés dans media/ ou private_media/ du dépôt")
