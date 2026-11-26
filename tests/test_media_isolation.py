"""Les tests ne doivent jamais écrire de fichiers dans le dépôt.

Dette notée en B1 : la fabrique de données (`tests/factories.py`) crée de vrais fichiers (pièces jointes, photos) dans
`MEDIA_ROOT`, donc `media/` du dépôt, et chaque exécution les y laissait. Le lanceur de tests (`src/test_runner.py`) place
`MEDIA_ROOT` et `PRIVATE_MEDIA_ROOT` dans un dossier temporaire, supprimé à la fin de l'exécution.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase

from md_travaux.models import FICHE_PHOTO
from tests.factories import make

REPOSITORY = Path(settings.BASE_DIR).resolve()


class MediaIsolationTests(SimpleTestCase):
    def test_the_public_and_private_file_folders_are_outside_the_repository(self):
        for name in ("MEDIA_ROOT", "PRIVATE_MEDIA_ROOT"):
            with self.subTest(reglage=name):
                folder = Path(getattr(settings, name)).resolve()
                self.assertFalse(folder.is_relative_to(REPOSITORY), f"{name} pointe dans le dépôt : {folder}")

    def test_the_two_folders_are_distinct(self):
        self.assertNotEqual(Path(settings.MEDIA_ROOT).resolve(), Path(settings.PRIVATE_MEDIA_ROOT).resolve())


class FactoryFilesTests(TestCase):
    def test_a_factory_file_lands_in_the_temporary_folder_not_in_the_repository(self):
        owner = User.objects.create_user("alice", "alice@agence-a.fr")
        photo = make(FICHE_PHOTO, owner)
        self.assertTrue(photo.upload, "témoin : la fabrique a bien créé un fichier")
        self.assertTrue(Path(photo.upload.path).is_file())
        self.assertFalse(Path(photo.upload.path).resolve().is_relative_to(REPOSITORY), photo.upload.path)


class TemporaryFoldersAreCleanedTests(SimpleTestCase):
    """Les dossiers temporaires que les modules de test créent À L'IMPORT disparaissent aussi à la fin de l'exécution.

    Onze modules appellent `tempfile.mkdtemp` au chargement (dossier de médias de leurs tests) et ne le supprimaient jamais :
    506 dossiers, 72 Mo laissés dans /tmp. Le lanceur redirige `tempfile` vers son propre dossier, supprimé à la fin.
    """
    # Quelques modules qui créent un dossier temporaire à l'import : l'exécution doit n'en laisser aucun.
    LABELS = ["tests.test_scope_organisation", "tests.test_leases", "tests.test_home"]

    def test_a_run_leaves_nothing_behind_in_the_temporary_folder(self):
        with tempfile.TemporaryDirectory() as surveille, tempfile.TemporaryDirectory() as base:
            env = {**os.environ, "TMPDIR": surveille, "DJANGO_DEBUG": "true", "DJANGO_SQLITE_PATH": str(Path(base) / "t.sqlite3")}
            env.pop("DJANGO_DATABASE_URL", None)  # la base de l'exécution imbriquée est SQLite : jamais celle de l'exécution en cours
            resultat = subprocess.run([sys.executable, "manage.py", "test", *self.LABELS], cwd=REPOSITORY, env=env,  # noqa: S603 - arguments internes fixes, sans shell
                                      capture_output=True, text=True, timeout=300, check=False)
            self.assertEqual(resultat.returncode, 0, resultat.stderr[-800:])
            self.assertEqual(sorted(os.listdir(surveille)), [], "l'exécution a laissé des dossiers temporaires")

    def test_the_temporary_folder_of_the_current_run_is_the_runners_own(self):
        courant = Path(tempfile.gettempdir()).resolve()
        self.assertEqual(courant.name, "tmp")
        self.assertTrue(courant.parent.name.startswith("abad-tests-"), courant)
        nouveau = Path(tempfile.mkdtemp(prefix="abad-preuve-"))
        self.addCleanup(nouveau.rmdir)
        self.assertEqual(nouveau.resolve().parent, courant)


class RunnerFolderFailuresTests(SimpleTestCase):
    """Les deux entrées-sorties fichier du lanceur : création du sous-dossier temporaire et suppression finale."""

    def test_a_failure_to_create_the_temporary_subfolder_leaves_nothing_behind_and_keeps_the_redirection(self):
        import unittest.mock as mock
        from django.test.runner import DiscoverRunner
        from src.test_runner import IsolatedFilesRunner
        avant = sorted(os.listdir(tempfile.gettempdir()))
        redirection = tempfile.tempdir
        with mock.patch.object(DiscoverRunner, "setup_test_environment"), \
                mock.patch.object(Path, "mkdir", side_effect=PermissionError(13, "Permission denied")), self.assertRaises(PermissionError):
            IsolatedFilesRunner().setup_test_environment()
        self.assertEqual(sorted(os.listdir(tempfile.gettempdir())), avant, "un dossier temporaire a été laissé")
        self.assertEqual(tempfile.tempdir, redirection)

    def test_a_folder_that_cannot_be_removed_never_fails_a_green_run(self):
        import unittest.mock as mock
        from django.test.runner import DiscoverRunner
        from src.test_runner import IsolatedFilesRunner
        with tempfile.TemporaryDirectory() as base:
            racine = Path(base) / "abad-tests-recalcitrant"
            (racine / "interdit").mkdir(parents=True)
            (racine / "interdit" / "fichier").write_text("x", encoding="utf-8")
            os.chmod(racine / "interdit", 0o000)
            if os.geteuid() == 0 or os.access(racine / "interdit", os.R_OK):
                os.chmod(racine / "interdit", 0o700)
                self.skipTest("les droits du système ne bloquent pas la suppression ici (root ou système de fichiers sans droits)")
            lanceur = IsolatedFilesRunner()
            lanceur._dossier_temporaire = racine
            ancien = tempfile.tempdir
            self.addCleanup(setattr, tempfile, "tempdir", ancien)          # quoi qu'il arrive, ne pas laisser la redirection simulée
            lanceur._ancien_tempdir = ancien
            tempfile.tempdir = str(racine)                                  # la redirection que le lanceur a installée au démarrage
            lanceur._reglages = mock.Mock()
            try:
                with mock.patch.object(DiscoverRunner, "teardown_test_environment") as parent:
                    lanceur.teardown_test_environment()      # ne doit lever aucune exception
                lanceur._reglages.disable.assert_called_once_with()          # les réglages sont bien restaurés malgré le dossier récalcitrant
                self.assertEqual(tempfile.tempdir, ancien)                   # la redirection des dossiers temporaires aussi
                parent.assert_called_once()                                  # et la suite du nettoyage a bien lieu
                self.assertTrue(racine.exists(), "le dossier récalcitrant n'a pas pu être supprimé : le cas est bien exercé")
            finally:
                os.chmod(racine / "interdit", 0o700)
