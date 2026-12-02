"""D-QA-2 : les sessions sont dans un cache serveur (Redis) quand `DJANGO_REDIS_URL` est défini, pour que les écrans survivent à une panne de base.

Sans cette variable : comportement inchangé (sessions en base, cache local). L'adresse contient le mot de passe : aucun message d'erreur ne la reproduit.
"""
import unittest

from redis.exceptions import ConnectionError as RedisConnectionError

from src.cacheurl import session_et_cache_depuis_env

SANS = {}


class SessionCacheTests(unittest.TestCase):
    def test_without_the_variable_nothing_changes(self):
        caches, moteur = session_et_cache_depuis_env(SANS)
        self.assertIsNone(moteur)
        self.assertEqual(caches["default"]["BACKEND"], "django.core.cache.backends.locmem.LocMemCache")

    def test_a_redis_url_moves_sessions_to_the_server_cache(self):
        caches, moteur = session_et_cache_depuis_env({"DJANGO_REDIS_URL": "redis://:s3cret@cache:6379/0"})
        self.assertEqual(moteur, "core.session_cache")
        self.assertEqual(caches["default"]["BACKEND"], "django.core.cache.backends.redis.RedisCache")
        self.assertEqual(caches["default"]["LOCATION"], "redis://:s3cret@cache:6379/0")

    def test_a_bad_scheme_is_refused_without_echoing_the_url(self):
        with self.assertRaises(RuntimeError) as ctx:
            session_et_cache_depuis_env({"DJANGO_REDIS_URL": "http://:s3cret@cache:6379/0"})
        self.assertNotIn("s3cret", str(ctx.exception))

    def test_a_blank_value_is_ignored(self):
        self.assertIsNone(session_et_cache_depuis_env({"DJANGO_REDIS_URL": "  "})[1])


class SondeDuCacheTests(unittest.TestCase):
    """`/readyz/` signale un cache de session injoignable (sinon plus personne ne peut se connecter) ; sans Redis, le cache n'est pas sondé."""

    def setUp(self):
        from django.test import Client
        self.client = Client()

    def test_an_unreachable_session_cache_makes_readyz_unavailable_without_leaking(self):
        from unittest import mock
        from django.test import override_settings
        with override_settings(SESSION_ENGINE=MOTEUR), mock.patch("core.health.caches") as caches, self.assertLogs("core.health", level="ERROR"):
            caches.__getitem__.return_value.set.side_effect = RedisConnectionError("redis://:s3cret@cache:6379")
            reponse = self.client.get("/readyz/")
        self.assertEqual(reponse.status_code, 503)
        self.assertNotIn("s3cret", reponse.content.decode())

    def test_without_a_server_cache_it_is_not_probed(self):
        from unittest import mock
        with mock.patch("core.health.caches") as caches:
            self.client.get("/readyz/")
        caches.__getitem__.assert_not_called()


MOTEUR = "core.session_cache"


class PanneDeRedisEnCoursDeRequeteTests(unittest.TestCase):
    """Redis injoignable pendant une requête (lecture de la session) : 503 lisible, jamais la page 500, aucun détail (l'adresse contient le mot de passe).

    Django transforme toute exception de vue ou de middleware en 500 AVANT qu'un middleware extérieur la voie : la prise est le gestionnaire 500 du projet.
    """

    def _requete_avec_session_en_panne(self, erreur):
        from unittest import mock

        from django.test import Client, override_settings
        from django.urls import reverse
        client = Client(raise_request_exception=False)
        with override_settings(SESSION_ENGINE=MOTEUR), \
                mock.patch("django.core.cache.backends.locmem.LocMemCache.get", side_effect=erreur):
            client.cookies["sessionid"] = "x" * 32
            return client.get(reverse("grand_livre"))

    def test_a_redis_error_while_reading_the_session_is_a_503_with_the_readable_message(self):
        with self.assertLogs("core.erreurs", level="ERROR"):
            reponse = self._requete_avec_session_en_panne(RedisConnectionError("redis://:s3cret@cache:6379"))
        self.assertEqual(reponse.status_code, 503)
        self.assertIn("momentanément indisponible", reponse.content.decode())
        self.assertNotIn("s3cret", reponse.content.decode())
        self.assertEqual(reponse["Retry-After"], "30")

    def test_without_the_server_error_a_missing_session_is_just_a_missing_session(self):
        """Une clé inconnue reste une session vide (comportement de Django) : seule une panne de Redis est signalée."""
        from django.test import Client, override_settings
        from django.urls import reverse
        with override_settings(SESSION_ENGINE=MOTEUR, CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}):
            client = Client(raise_request_exception=False)
            client.cookies["sessionid"] = "x" * 32
            self.assertEqual(client.get(reverse("grand_livre")).status_code, 302)

    def test_any_other_error_keeps_the_project_500_page(self):
        from django.test import RequestFactory

        from core.erreurs import erreur_500
        try:
            raise RuntimeError("autre-erreur")
        except RuntimeError:
            reponse = erreur_500(RequestFactory().get("/"))
        self.assertEqual(reponse.status_code, 500)
        self.assertNotIn("autre-erreur", reponse.content.decode())
