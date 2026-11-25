"""Lanceur de tests : les fichiers que les tests créent ne vont jamais dans le dépôt.

La fabrique de données crée de vrais fichiers (pièces jointes, photos). Sans ce lanceur ils atterrissent dans `media/` du
dépôt et chaque exécution les y laisse. `MEDIA_ROOT` et `PRIVATE_MEDIA_ROOT` sont placés dans un dossier temporaire, supprimé
à la fin ; les tests qui ont besoin d'un autre dossier le règlent eux-mêmes (`override_settings`).
"""
import shutil
import tempfile
from pathlib import Path

from django.test import override_settings
from django.test.runner import DiscoverRunner


class IsolatedFilesRunner(DiscoverRunner):
    def setup_test_environment(self, **kwargs):
        super().setup_test_environment(**kwargs)
        self._dossier_temporaire = Path(tempfile.mkdtemp(prefix="abad-tests-"))
        self._reglages = override_settings(MEDIA_ROOT=self._dossier_temporaire / "media",
                                           PRIVATE_MEDIA_ROOT=self._dossier_temporaire / "private_media")
        self._reglages.enable()

    def teardown_test_environment(self, **kwargs):
        self._reglages.disable()
        # Nettoyage seulement : un dossier temporaire qui résiste ne doit pas faire échouer une exécution réussie.
        shutil.rmtree(self._dossier_temporaire, ignore_errors=True)
        super().teardown_test_environment(**kwargs)
