"""Lanceur de tests : les fichiers que les tests créent ne vont jamais dans le dépôt.

La fabrique de données crée de vrais fichiers (pièces jointes, photos). Sans ce lanceur ils atterrissent dans `media/` du
dépôt et chaque exécution les y laisse. `MEDIA_ROOT` et `PRIVATE_MEDIA_ROOT` sont placés dans un dossier temporaire, supprimé
à la fin ; les tests qui ont besoin d'un autre dossier le règlent eux-mêmes (`override_settings`).

Le module `tempfile` est aussi redirigé vers un sous-dossier de ce dossier, car plusieurs modules de test appellent
`tempfile.mkdtemp` à l'import (leur dossier de médias) sans jamais le supprimer : le lanceur prépare l'environnement AVANT de
charger les tests, donc ces dossiers naissent dans le dossier du lanceur et disparaissent avec lui.

Les caches Django sont vidés avant CHAQUE test (`startTest`, donc avant `setUp`) : les limiteurs de débit comptent par adresse
(toujours 127.0.0.1 en test) dans un `LocMemCache` unique, et sans ce vidage un module qui frappe une route limitée fait
répondre 429 aux modules suivants selon l'ordre. Un test qui compte des appels dans un même test n'est pas touché : le vidage
a lieu entre les tests, jamais pendant. Garde : `tests/test_isolation_cache.py`.
"""
import shutil
import tempfile
import unittest
from pathlib import Path

from django.core.cache import caches
from django.core.cache.backends.locmem import LocMemCache
from django.test import override_settings
from django.test.runner import DiscoverRunner


def vider_les_caches():
    """Vide les caches en mémoire locale ; un cache partagé (Redis, Memcached) n'appartient pas au lanceur de tests."""
    for cache in caches.all():
        if isinstance(cache, LocMemCache):
            cache.clear()


def oublier_etat_de_module():
    """Remet à zéro l'état gardé dans des variables de module : le cache de « migrations appliquées » de `/readyz/` (10 s)."""
    from core import health
    health.oublier_cache_migrations()


def avec_cache_vide(classe_resultat):
    """Dérive une classe de résultat qui vide les caches au début de chaque test."""

    class ResultatCacheVide(classe_resultat):
        def startTest(self, test):
            vider_les_caches()
            oublier_etat_de_module()
            super().startTest(test)

    ResultatCacheVide.__name__ = f"{classe_resultat.__name__}CacheVide"
    return ResultatCacheVide


class IsolatedFilesRunner(DiscoverRunner):
    def setup_test_environment(self, **kwargs):
        super().setup_test_environment(**kwargs)
        self._dossier_temporaire = Path(tempfile.mkdtemp(prefix="abad-tests-"))
        self._ancien_tempdir = tempfile.tempdir
        try:
            (self._dossier_temporaire / "tmp").mkdir()
        except OSError:
            shutil.rmtree(self._dossier_temporaire, ignore_errors=True)    # ne laisser aucun dossier derrière un démarrage raté
            raise
        tempfile.tempdir = str(self._dossier_temporaire / "tmp")
        self._reglages = override_settings(MEDIA_ROOT=self._dossier_temporaire / "media",
                                           PRIVATE_MEDIA_ROOT=self._dossier_temporaire / "private_media")
        self._reglages.enable()

    def get_resultclass(self):
        return avec_cache_vide(super().get_resultclass() or unittest.TextTestResult)

    def teardown_test_environment(self, **kwargs):
        self._reglages.disable()
        tempfile.tempdir = self._ancien_tempdir
        # Nettoyage seulement : un dossier temporaire qui résiste ne doit pas faire échouer une exécution réussie.
        shutil.rmtree(self._dossier_temporaire, ignore_errors=True)
        super().teardown_test_environment(**kwargs)
