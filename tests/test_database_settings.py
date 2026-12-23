"""R4.3 : la base est choisie par l'environnement (DJANGO_DATABASE_URL), jamais écrite dans le code."""
import json
import os
import secrets
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
READ = "import json, src.settings as s; print(json.dumps(s.DATABASES['default'], default=str))"


def load(extra=None, debug="true"):
    env = {"PATH": os.environ.get("PATH", ""), "PYTHONPATH": str(ROOT), "DJANGO_DEBUG": debug,
           "DJANGO_SECRET_KEY": secrets.token_urlsafe(60), "DJANGO_SQLITE_PATH": "/srv/donnees/base.sqlite3", "DJANGO_ALLOWED_HOSTS": "exemple.test", **(extra or {})}
    done = subprocess.run([sys.executable, "-c", READ], env=env, cwd=ROOT, capture_output=True, text=True)  # noqa: S603 - arguments internes fixes, sans shell
    if done.returncode != 0:
        raise RuntimeError(done.stderr.strip().splitlines()[-1] if done.stderr.strip() else "échec")
    return json.loads(done.stdout.strip().splitlines()[-1])


class DatabaseUrlTests(unittest.TestCase):
    def test_default_is_the_local_sqlite_file(self):
        conf = load({"DJANGO_DEBUG": "true", "DJANGO_SQLITE_PATH": ""})  # en production, ce défaut est refusé (SEC-03)
        self.assertTrue(conf["ENGINE"].endswith("sqlite3") and conf["NAME"].endswith("db.sqlite3"))

    def test_a_postgres_url_is_parsed_into_settings(self):
        conf = load({"DJANGO_DATABASE_URL": "postgresql://agence:pa%40ss%2Fword@db.interne:6543/abad"})
        self.assertEqual(conf["ENGINE"], "django.db.backends.postgresql")
        self.assertEqual((conf["NAME"], conf["USER"], conf["HOST"], conf["PORT"]), ("abad", "agence", "db.interne", "6543"))
        self.assertEqual(conf["PASSWORD"], "pa@ss/word", "le mot de passe doit être décodé (caractères réservés)")

    def test_the_postgres_scheme_alias_works(self):
        self.assertEqual(load({"DJANGO_DATABASE_URL": "postgres://u:p@h/n"})["ENGINE"], "django.db.backends.postgresql")

    def test_a_remote_database_requires_tls_in_production_unless_stated(self):
        remote = load({"DJANGO_DATABASE_URL": "postgresql://u:p@db.interne/abad", "DJANGO_HSTS_SECONDS": "3600"}, debug="false")
        self.assertEqual(remote["OPTIONS"]["sslmode"], "require")
        explicit = load({"DJANGO_DATABASE_URL": "postgresql://u:p@db.interne/abad?sslmode=verify-full"}, debug="false")
        self.assertEqual(explicit["OPTIONS"]["sslmode"], "verify-full")

    def test_a_local_database_does_not_force_tls(self):
        local = load({"DJANGO_DATABASE_URL": "postgresql://u:p@localhost/abad"}, debug="false")
        self.assertNotIn("sslmode", local.get("OPTIONS", {}))

    def test_connections_are_reused_and_checked(self):
        conf = load({"DJANGO_DATABASE_URL": "postgresql://u:p@h/n"})
        self.assertGreater(conf["CONN_MAX_AGE"], 0)
        self.assertTrue(conf["CONN_HEALTH_CHECKS"])

    def test_invalid_inputs_fail_at_startup_with_a_clear_message(self):
        for url in ("mysql://u:p@h/n", "postgresql://u:p@h", "postgresql://u:p@h/n?sslmode=nimporte", "pas-une-url", "postgresql://u:p@h:abc/n"):
            with self.subTest(url=url), self.assertRaises(RuntimeError):
                load({"DJANGO_DATABASE_URL": url})

    def test_the_error_message_never_contains_the_password(self):
        secret = "motdepasse-" + secrets.token_hex(6)
        try:
            load({"DJANGO_DATABASE_URL": f"mysql://u:{secret}@h/n"})
        except RuntimeError as exc:
            self.assertNotIn(secret, str(exc))
        else:
            self.fail("une URL invalide doit être refusée")

    def test_sqlite_url_and_legacy_path_variable_still_work(self):
        self.assertEqual(load({"DJANGO_DATABASE_URL": "sqlite:////srv/x.sqlite3"})["NAME"], "/srv/x.sqlite3")
        self.assertEqual(load({"DJANGO_SQLITE_PATH": "/srv/y.sqlite3"})["NAME"], "/srv/y.sqlite3")

    def test_the_url_wins_over_the_sqlite_path_variable(self):
        conf = load({"DJANGO_DATABASE_URL": "postgresql://u:p@h/n", "DJANGO_SQLITE_PATH": "/srv/y.sqlite3"})
        self.assertEqual(conf["ENGINE"], "django.db.backends.postgresql")
