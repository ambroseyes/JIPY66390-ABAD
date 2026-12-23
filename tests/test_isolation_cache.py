"""Garde d'isolation : le lanceur vide les caches Django avant chaque test (TEST-01).

Les limiteurs (`identites/limitation.py`, `accounts/utility/login_throttle.py`) comptent par adresse dans un cache LocMem
partagé entre tous les modules ; le client de test a toujours la même adresse. Sans vidage central, un module qui frappe une
route limitée fait répondre 429 aux modules suivants.

Les deux tests sentinelles dépendent de l'ordre alphabétique de `unittest` (`test_a_` avant `test_b_`) : le premier laisse un
état dans le cache, le second exige de ne pas le voir. Ils échouent si le lanceur ne vide pas le cache entre deux tests.
"""
from unittest import mock

from django.core.cache import cache, caches
from django.test import SimpleTestCase, TestCase

CLE = "sentinelle-isolation-cache"
CLE_COMPTEUR = "sentinelle-compteur"


class SentinelleCacheParDefaut(SimpleTestCase):
    def test_a_laisse_un_etat_dans_le_cache(self):
        cache.set(CLE, "laisse-par-un-autre-test", 300)
        self.assertEqual(cache.get(CLE), "laisse-par-un-autre-test")

    def test_b_ne_voit_pas_l_etat_du_test_precedent(self):
        self.assertIsNone(cache.get(CLE), "le cache n'est pas vidé entre deux tests")


class SentinelleCompteurEnBase(TestCase):
    """Même garde avec un compteur incrémenté, comme le font les limiteurs."""

    def test_a_incremente_un_compteur(self):
        cache.add(CLE_COMPTEUR, 0, 300)
        for _ in range(5):
            cache.incr(CLE_COMPTEUR)
        self.assertEqual(cache.get(CLE_COMPTEUR), 5)

    def test_b_repart_d_un_compteur_vide(self):
        self.assertIsNone(cache.get(CLE_COMPTEUR), "le compteur du test précédent a fuité")


class ViderLesCachesNeCasseQueEntreLesTests(TestCase):
    def setUp(self):
        super().setUp()
        cache.set(CLE, "pose-dans-setup", 300)

    def test_un_etat_pose_dans_setup_survit_pendant_le_test(self):
        """Le vidage a lieu AVANT setUp : un test qui compte des appels dans un même test n'est pas perturbé."""
        self.assertEqual(cache.get(CLE), "pose-dans-setup")
        cache.set(CLE_COMPTEUR, 1, 300)
        self.assertEqual(cache.get(CLE_COMPTEUR), 1)

    def test_tous_les_caches_declares_sont_vides(self):
        # setUp a posé CLE dans le cache par défaut ; les autres caches, s'il y en a, doivent être vides au départ.
        for alias in (a for a in caches if a != "default"):
            self.assertIsNone(caches[alias].get(CLE))


class CachePartageJamaisVide(SimpleTestCase):
    """Un cache partagé (Redis, Memcached) n'appartient pas au lanceur de tests : seul un cache en mémoire locale est vidé."""

    def test_un_cache_qui_n_est_pas_en_memoire_locale_n_est_pas_vide(self):
        from src.test_runner import vider_les_caches

        partage = mock.Mock(spec=["clear"])
        with mock.patch("src.test_runner.caches.all", return_value=[partage]):
            vider_les_caches()
        partage.clear.assert_not_called()


class SentinelleCacheDesMigrations(SimpleTestCase):
    """`core.health` garde « tout est appliqué » 10 s dans une variable de module : sans remise à zéro entre deux tests, un test qui
    simule des migrations en attente reçoit 200 selon l'ordre (graine 987654321, `test_observabilite`)."""

    def test_a_laisse_le_cache_des_migrations_rempli(self):
        from core import health
        with mock.patch("core.health.migrations_en_attente", return_value=False):
            self.assertTrue(health.migrations_appliquees_en_cache())
        self.assertGreater(health._PRET_JUSQUA, 0.0)

    def test_b_ne_voit_pas_le_cache_des_migrations_du_test_precedent(self):
        from core import health
        self.assertEqual(health._PRET_JUSQUA, 0.0, "le cache des migrations de /readyz/ n'est pas remis à zéro entre deux tests")
