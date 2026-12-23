"""SEC-04, SEC-05, SEC-06 : en-têtes de sécurité, cache des pages authentifiées, journaux d'accès gunicorn."""
import os
import tempfile
import secrets
import subprocess
import sys
from pathlib import Path

from django.contrib.auth.models import AnonymousUser, User
from django.http import FileResponse, HttpResponse
from django.test import Client, RequestFactory, SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from src.middleware_en_tetes import EnTetesSecuriteMiddleware

RACINE = Path(__file__).resolve().parent.parent


def reponse_html(_request):
    return HttpResponse("<p>x</p>", content_type="text/html; charset=utf-8")


def passer(chemin, utilisateur, vue=reponse_html, url_name=None):
    requete = RequestFactory().get(chemin)
    requete.user = utilisateur
    if url_name:
        from django.urls import resolve
        requete.resolver_match = resolve(reverse(url_name))
    return EnTetesSecuriteMiddleware(vue)(requete)


class EnTetesSurPagesRealesTests(TestCase):
    def setUp(self):
        self.visiteur = Client()
        self.membre = Client()
        self.membre.force_login(User.objects.create_user("marie@agence.fr", "marie@agence.fr", secrets.token_urlsafe(16)))

    def test_public_page_carries_the_security_headers(self):
        reponse = self.visiteur.get(reverse("accounts_login"))
        self.assertEqual(reponse.status_code, 200)
        self.assertIn("camera=()", reponse["Permissions-Policy"])
        self.assertIn("Content-Security-Policy-Report-Only", reponse)
        self.assertEqual(reponse["X-Frame-Options"], "DENY")

    def test_authenticated_page_carries_the_security_headers_and_no_store(self):
        reponse = self.membre.get(reverse("accounts_mon_compte"))
        self.assertEqual(reponse.status_code, 200)
        self.assertIn("no-store", reponse["Cache-Control"])
        self.assertEqual(reponse["Pragma"], "no-cache")
        self.assertIn("Permissions-Policy", reponse)
        self.assertIn("Content-Security-Policy-Report-Only", reponse)

    def test_login_and_recovery_pages_are_not_cached(self):
        for nom in ("accounts_login", "password_reset", "password_reset_done"):
            with self.subTest(page=nom):
                reponse = self.visiteur.get(reverse(nom))
                self.assertEqual(reponse.status_code, 200)
                self.assertIn("no-store", reponse["Cache-Control"])

    def test_the_content_security_policy_never_blocks(self):
        reponse = self.visiteur.get(reverse("accounts_login"))
        self.assertNotIn("Content-Security-Policy", reponse)  # seul l'en-tête « Report-Only » existe


class MiddlewareTests(SimpleTestCase):
    def test_anonymous_page_outside_the_authentication_screens_is_left_cacheable(self):
        self.assertNotIn("Cache-Control", passer("/une-page-publique/", AnonymousUser()))

    def test_static_files_keep_their_cache(self):
        utilisateur = User(username="u", is_active=True)
        reponse = passer("/static/css/xxl.css", utilisateur, lambda r: HttpResponse("a{}", content_type="text/css"))
        self.assertNotIn("Cache-Control", reponse)
        reponse = passer("/static/js/theme.js", utilisateur)  # même servi en HTML par erreur : on ne touche pas à /static/
        self.assertNotIn("Cache-Control", reponse)

    def test_downloads_are_not_forced_to_no_store(self):
        def telechargement(_request):
            r = HttpResponse(b"%PDF", content_type="application/pdf")
            r["Content-Disposition"] = 'attachment; filename="bail.pdf"'
            return r
        self.assertNotIn("Cache-Control", passer("/XXL-IMMO/doc/1/", User(username="u"), telechargement))

    def test_non_html_authenticated_response_is_left_alone(self):
        def jsonv(_request):
            return HttpResponse("{}", content_type="application/json")
        self.assertNotIn("Cache-Control", passer("/XXL-IMMO/api/", User(username="u"), jsonv))

    def test_a_cache_control_set_by_the_view_is_respected(self):
        def vue(_request):
            r = reponse_html(_request)
            r["Cache-Control"] = "max-age=60, private"
            return r
        self.assertEqual(passer("/XXL-IMMO/x/", User(username="u"), vue)["Cache-Control"], "max-age=60, private")

    def test_authenticated_html_gets_no_store_private(self):
        reponse = passer("/XXL-IMMO/x/", User(username="u"))
        self.assertEqual(reponse["Cache-Control"], "no-store, private")
        self.assertEqual(reponse["Pragma"], "no-cache")

    def test_permissions_policy_disables_sensors_and_payment(self):
        politique = passer("/x/", AnonymousUser())["Permissions-Policy"]
        for fonction in ("camera", "microphone", "geolocation", "payment"):
            self.assertIn(f"{fonction}=()", politique)

    def test_report_only_policy_is_restrictive_but_covers_what_templates_use(self):
        csp = passer("/x/", AnonymousUser())["Content-Security-Policy-Report-Only"]
        for directive in ("default-src 'self'", "script-src 'self'", "object-src 'none'", "frame-ancestors 'none'", "base-uri 'self'"):
            self.assertIn(directive, csp)
        self.assertNotIn("*", csp.replace("'self'", ""))

    def test_a_policy_already_set_by_a_view_is_not_overwritten(self):
        def vue(_request):
            r = reponse_html(_request)
            r["Permissions-Policy"] = "camera=(self)"
            return r
        self.assertEqual(passer("/x/", AnonymousUser(), vue)["Permissions-Policy"], "camera=(self)")


class HstsTests(TestCase):
    def test_hsts_is_absent_by_default_outside_production(self):
        reponse = self.client.get(reverse("accounts_login"), secure=True)
        self.assertNotIn("Strict-Transport-Security", reponse)

    @override_settings(SECURE_HSTS_SECONDS=3600, SECURE_HSTS_INCLUDE_SUBDOMAINS=False, SECURE_HSTS_PRELOAD=False)
    def test_hsts_follows_the_setting_over_https(self):
        reponse = self.client.get(reverse("accounts_login"), secure=True)
        self.assertEqual(reponse["Strict-Transport-Security"], "max-age=3600")

    def _reglages_avec(self, **env):
        base = {k: v for k, v in os.environ.items() if not k.startswith("DJANGO_")}
        base.update({"DJANGO_DEBUG": "false", "DJANGO_ALLOWED_HOSTS": "exemple.test", "DJANGO_SECRET_KEY": secrets.token_urlsafe(60), "DJANGO_SQLITE_PATH": os.path.join(tempfile.gettempdir(), "abad-hsts.sqlite3"), "PYTHONDONTWRITEBYTECODE": "1",
                     "DJANGO_SETTINGS_MODULE": "src.settings"}, **env)
        code = "from django.conf import settings as s; print(s.SECURE_HSTS_SECONDS, s.SECURE_HSTS_INCLUDE_SUBDOMAINS, s.SECURE_HSTS_PRELOAD)"
        sortie = subprocess.run([sys.executable, "-c", code], env=base, cwd=RACINE, capture_output=True, text=True, check=True)
        return sortie.stdout.split()

    def test_production_settings_read_the_environment_with_a_safe_default(self):
        self.assertEqual(self._reglages_avec(), ["0", "False", "False"])
        self.assertEqual(self._reglages_avec(DJANGO_HSTS_SECONDS="3600"), ["3600", "False", "False"])


class JournauxGunicornTests(SimpleTestCase):
    def test_access_log_format_has_neither_the_request_line_nor_the_query_nor_the_referer(self):
        for nom in ("Dockerfile", "Procfile"):
            texte = (RACINE / nom).read_text(encoding="utf-8")
            with self.subTest(fichier=nom):
                self.assertIn("--access-logformat", texte)
                for interdit in ("%(r)s", "%(q)s", "%(f)s", "%(R)s"):
                    self.assertNotIn(interdit, texte)
                self.assertIn("%(U)s", texte)
