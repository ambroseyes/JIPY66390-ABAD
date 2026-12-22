"""SEC-07 : `manage.py check --deploy` signale (avertissement, jamais un échec dur) l'absence de cache partagé et de DJANGO_BEHIND_TLS_PROXY hors DEBUG."""
from django.core.checks import Warning as AvertissementCheck
from django.test import SimpleTestCase, override_settings

from identites.checks import ID_CACHE_PARTAGE, ID_PROXY_TLS, verifier_limitation_deploiement

LOCMEM = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
REDIS = {"default": {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": "redis://cache:6379/0"}}


def _ids():
    return {message.id for message in verifier_limitation_deploiement(None)}


class VerificationDeploiementTests(SimpleTestCase):
    @override_settings(DEBUG=False, CACHES=LOCMEM, BEHIND_TLS_PROXY=False)
    def test_a_local_cache_and_no_proxy_flag_each_raise_a_warning(self):
        messages = verifier_limitation_deploiement(None)
        self.assertEqual({m.id for m in messages}, {ID_CACHE_PARTAGE, ID_PROXY_TLS})
        self.assertTrue(all(isinstance(m, AvertissementCheck) for m in messages))
        texte = " ".join(m.msg + (m.hint or "") for m in messages)
        self.assertIn("DJANGO_REDIS_URL", texte)
        self.assertIn("DJANGO_BEHIND_TLS_PROXY", texte)

    @override_settings(DEBUG=False, CACHES=REDIS, BEHIND_TLS_PROXY=True)
    def test_the_recette_configuration_raises_nothing(self):
        self.assertEqual(_ids(), set())

    @override_settings(DEBUG=True, CACHES=LOCMEM, BEHIND_TLS_PROXY=False)
    def test_nothing_is_reported_in_debug(self):
        self.assertEqual(_ids(), set())

    @override_settings(DEBUG=False, CACHES=REDIS, BEHIND_TLS_PROXY=False)
    def test_only_the_missing_item_is_reported(self):
        self.assertEqual(_ids(), {ID_PROXY_TLS})

    def test_the_check_is_registered_for_deploy_only(self):
        from django.core.checks.registry import registry
        self.assertIn(verifier_limitation_deploiement, registry.get_checks(include_deployment_checks=True))
        self.assertNotIn(verifier_limitation_deploiement, registry.get_checks(include_deployment_checks=False))
