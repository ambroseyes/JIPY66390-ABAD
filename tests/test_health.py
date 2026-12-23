"""R4.2 : point de santé pour le conteneur et l'orchestrateur ; réglages nécessaires au conteneur."""
import secrets
import json
import os
import subprocess
import sys
from pathlib import Path
from unittest import mock

from django.db import OperationalError
from django.test import TestCase
from django.urls import reverse

ROOT = Path(__file__).resolve().parent.parent


class HealthEndpointTests(TestCase):
    def test_it_answers_ok_without_authentication(self):
        response = self.client.get(reverse("healthz"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_it_reports_unavailable_when_the_database_is_down_without_leaking_details(self):
        with mock.patch("core.health.connection.ensure_connection", side_effect=OperationalError("password=secret host=db.interne")), \
                self.assertLogs("core.health", level="ERROR"):
            response = self.client.get(reverse("healthz"))
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"status": "unavailable"})
        self.assertNotIn("secret", response.content.decode())

    def test_it_is_read_only(self):
        self.assertEqual(self.client.post(reverse("healthz")).status_code, 405)

    def test_it_is_not_cached(self):
        self.assertIn("no-store", self.client.get(reverse("healthz"))["Cache-Control"])


def settings_of(extra, names):
    env = {"PATH": os.environ.get("PATH", ""), "PYTHONPATH": str(ROOT), "DJANGO_DEBUG": "false",
           "DJANGO_SECRET_KEY": secrets.token_urlsafe(60), "DJANGO_SQLITE_PATH": "/srv/donnees/base.sqlite3", "DJANGO_ALLOWED_HOSTS": "exemple.test", **extra}
    code = "import json, src.settings as s; print(json.dumps({n: str(getattr(s, n, None)) for n in %r}))" % (names,)
    done = subprocess.run([sys.executable, "-c", code], env=env, cwd=ROOT, capture_output=True, text=True)  # noqa: S603 - arguments internes fixes, sans shell
    assert done.returncode == 0, done.stderr[-300:]
    return json.loads(done.stdout.strip().splitlines()[-1])


class ContainerSettingsTests(TestCase):
    def test_the_health_check_is_exempt_from_the_https_redirect(self):
        """Le contrôle de santé interne arrive en HTTP simple : sans exemption, il serait redirigé et échouerait."""
        conf = settings_of({}, ["SECURE_REDIRECT_EXEMPT"])
        self.assertIn("healthz", conf["SECURE_REDIRECT_EXEMPT"])

    def test_static_files_are_collected_to_a_configurable_folder_and_served_by_the_app(self):
        conf = settings_of({"DJANGO_STATIC_ROOT": "/srv/static"}, ["STATIC_ROOT", "MIDDLEWARE"])
        self.assertEqual(conf["STATIC_ROOT"], "/srv/static")
        self.assertIn("whitenoise.middleware.WhiteNoiseMiddleware", conf["MIDDLEWARE"])
        order = eval(conf["MIDDLEWARE"])
        self.assertLess(order.index("django.middleware.security.SecurityMiddleware"),
                        order.index("whitenoise.middleware.WhiteNoiseMiddleware"))

    def test_media_and_private_documents_live_in_configurable_folders(self):
        conf = settings_of({"DJANGO_MEDIA_ROOT": "/data/media", "DJANGO_PRIVATE_MEDIA_ROOT": "/data/prive"},
                           ["MEDIA_ROOT", "PRIVATE_MEDIA_ROOT"])
        self.assertEqual((conf["MEDIA_ROOT"], conf["PRIVATE_MEDIA_ROOT"]), ("/data/media", "/data/prive"))

    def test_private_documents_are_never_inside_the_public_media_folder_by_default(self):
        conf = settings_of({}, ["MEDIA_ROOT", "PRIVATE_MEDIA_ROOT"])
        self.assertFalse(conf["PRIVATE_MEDIA_ROOT"].startswith(conf["MEDIA_ROOT"].rstrip("/") + "/"))
