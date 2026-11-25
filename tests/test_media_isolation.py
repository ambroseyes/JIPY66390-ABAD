"""Les tests ne doivent jamais écrire de fichiers dans le dépôt.

Dette notée en B1 : la fabrique de données (`tests/factories.py`) crée de vrais fichiers (pièces jointes, photos) dans
`MEDIA_ROOT`, donc `media/` du dépôt, et chaque exécution les y laissait. Le lanceur de tests (`src/test_runner.py`) place
`MEDIA_ROOT` et `PRIVATE_MEDIA_ROOT` dans un dossier temporaire, supprimé à la fin de l'exécution.
"""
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
