"""Réglages de production : HTTPS derrière un proxy, cookies, HSTS, journalisation.

Les réglages sont lus à l'import ; chaque cas s'exécute donc dans un interpréteur séparé
avec un environnement entièrement contrôlé (aucune variable héritée).
"""
import secrets
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROD = {"DJANGO_DEBUG": "false", "DJANGO_SECRET_KEY": secrets.token_urlsafe(60), "DJANGO_SQLITE_PATH": "/srv/donnees/base.sqlite3", "DJANGO_ALLOWED_HOSTS": "exemple.test"}
READ = ("import json, src.settings as s; print(json.dumps({k: getattr(s, k, None) for k in "
        "('SECURE_PROXY_SSL_HEADER','SECURE_SSL_REDIRECT','SESSION_COOKIE_SECURE','CSRF_COOKIE_SECURE',"
        "'SECURE_HSTS_SECONDS','SECURE_HSTS_INCLUDE_SUBDOMAINS','SECURE_HSTS_PRELOAD','LOGGING','CSRF_TRUSTED_ORIGINS')}))")


def load_settings(extra=None):
    env = {"PATH": os.environ.get("PATH", ""), "PYTHONPATH": str(ROOT), **PROD, **(extra or {})}
    done = subprocess.run([sys.executable, "-c", READ], env=env, cwd=ROOT, capture_output=True, text=True)  # noqa: S603 - arguments internes fixes, sans shell
    if done.returncode != 0:
        raise AssertionError(done.stderr[-400:])
    return json.loads(done.stdout.strip().splitlines()[-1])


class ProductionSettingsTests(unittest.TestCase):
    def test_cookies_and_redirect_are_secure(self):
        conf = load_settings()
        self.assertTrue(conf["SESSION_COOKIE_SECURE"] and conf["CSRF_COOKIE_SECURE"] and conf["SECURE_SSL_REDIRECT"])

    def test_proxy_header_is_not_trusted_by_default(self):
        """Faire confiance à X-Forwarded-Proto sans proxy permet de simuler HTTPS."""
        self.assertIsNone(load_settings()["SECURE_PROXY_SSL_HEADER"])

    def test_proxy_header_is_trusted_only_when_explicitly_enabled(self):
        conf = load_settings({"DJANGO_BEHIND_TLS_PROXY": "true"})
        self.assertEqual(conf["SECURE_PROXY_SSL_HEADER"], ["HTTP_X_FORWARDED_PROTO", "https"])

    def test_hsts_subdomains_follow_the_hsts_duration(self):
        conf = load_settings({"DJANGO_HSTS_SECONDS": "31536000"})
        self.assertEqual(conf["SECURE_HSTS_SECONDS"], 31536000)
        self.assertFalse(conf["SECURE_HSTS_INCLUDE_SUBDOMAINS"], "ne pas étendre aux sous-domaines sans décision")

    def test_logging_is_configured_and_does_not_disable_django_loggers(self):
        logging_conf = load_settings()["LOGGING"]
        self.assertIsNotNone(logging_conf)
        self.assertEqual(logging_conf["version"], 1)
        self.assertFalse(logging_conf["disable_existing_loggers"])
        self.assertIn("django.security", logging_conf["loggers"])

    def test_hsts_subdomains_and_preload_are_off_by_default_and_opt_in(self):
        """Choix irréversibles (sous-domaines, liste de préchargement des navigateurs) : jamais par défaut."""
        default = load_settings({"DJANGO_HSTS_SECONDS": "3600"})
        self.assertFalse(default["SECURE_HSTS_INCLUDE_SUBDOMAINS"] or default["SECURE_HSTS_PRELOAD"])
        opted = load_settings({"DJANGO_HSTS_SECONDS": "31536000", "DJANGO_HSTS_INCLUDE_SUBDOMAINS": "true",
                               "DJANGO_HSTS_PRELOAD": "true"})
        self.assertTrue(opted["SECURE_HSTS_INCLUDE_SUBDOMAINS"] and opted["SECURE_HSTS_PRELOAD"])

    def test_the_sqlite_path_is_configurable_and_defaults_to_the_project_file(self):
        read_db = ("import json, src.settings as s; print(json.dumps(str(s.DATABASES['default']['NAME'])))")
        import subprocess, sys, os, json
        env = {"PATH": os.environ.get("PATH", ""), "PYTHONPATH": str(ROOT), "DJANGO_DEBUG": "true"}
        default = json.loads(subprocess.run([sys.executable, "-c", read_db], env=env, cwd=ROOT, capture_output=True, text=True).stdout)  # noqa: S603 - arguments internes fixes, sans shell
        self.assertTrue(default.endswith("db.sqlite3"))
        moved = json.loads(subprocess.run([sys.executable, "-c", read_db], env={**env, "DJANGO_SQLITE_PATH": "/srv/ailleurs.sqlite3"},  # noqa: S603 - arguments internes fixes, sans shell
                                          cwd=ROOT, capture_output=True, text=True).stdout)
        self.assertEqual(moved, "/srv/ailleurs.sqlite3")

    def test_a_hsts_duration_that_is_not_an_integer_stops_the_start_with_a_clear_message(self):
        env = {"PATH": os.environ.get("PATH", ""), "PYTHONPATH": str(ROOT), **PROD, "DJANGO_HSTS_SECONDS": "une-semaine"}
        done = subprocess.run([sys.executable, "-c", READ], env=env, cwd=ROOT, capture_output=True, text=True)  # noqa: S603 - arguments internes fixes, sans shell
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("DJANGO_HSTS_SECONDS doit être un entier", done.stderr)
        self.assertNotIn(PROD["DJANGO_SECRET_KEY"], done.stderr + done.stdout)


class CsrfTrustedOriginsTests(unittest.TestCase):
    """Derrière un proxy, un formulaire envoyé depuis https://demo.exemple.com doit être accepté, rien de plus."""

    def test_no_origin_is_trusted_by_default(self):
        self.assertEqual(load_settings()["CSRF_TRUSTED_ORIGINS"], [])

    def test_origins_come_from_the_environment_one_per_comma_without_blanks(self):
        conf = load_settings({"DJANGO_CSRF_TRUSTED_ORIGINS": " https://demo.exemple.com , ,https://autre.exemple.com "})
        self.assertEqual(conf["CSRF_TRUSTED_ORIGINS"], ["https://demo.exemple.com", "https://autre.exemple.com"])

    def test_an_origin_without_scheme_is_refused_at_startup(self):
        """Django l'ignorerait en silence, ou échouerait au premier formulaire : mieux vaut échouer au démarrage."""
        with self.assertRaises(AssertionError) as raised:
            load_settings({"DJANGO_CSRF_TRUSTED_ORIGINS": "demo.exemple.com"})
        self.assertIn("DJANGO_CSRF_TRUSTED_ORIGINS", str(raised.exception))

    def test_a_plain_http_origin_is_refused_in_production(self):
        with self.assertRaises(AssertionError):
            load_settings({"DJANGO_CSRF_TRUSTED_ORIGINS": "http://demo.exemple.com"})

    def test_a_wildcard_origin_is_refused(self):
        """Un joker élargirait la confiance à tous les sous-domaines, y compris ceux d'un tiers."""
        with self.assertRaises(AssertionError):
            load_settings({"DJANGO_CSRF_TRUSTED_ORIGINS": "https://*.exemple.com"})

