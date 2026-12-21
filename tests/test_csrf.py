"""La protection CSRF est active partout : aucune vue exemptée, et tous les formulaires portent un jeton."""
import re
import secrets
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.urls import reverse

from tests.test_pages_smoke import SKIPPED_PREFIXES, parameterless_routes
from django.urls import get_resolver

APPS = ["accounts", "annonces", "md_GED", "md_cptable", "md_extranet", "md_finance", "md_reg", "md_travaux", "md_locative"]


class CsrfProtectionTests(TestCase):
    def test_no_view_is_exempted_from_csrf(self):
        offenders = []
        for app in APPS:
            for path in (Path(settings.BASE_DIR) / app).rglob("*.py"):
                if "migrations" not in path.parts and "csrf_exempt" in path.read_text():
                    offenders.append(str(path.relative_to(settings.BASE_DIR)))
        self.assertEqual(offenders, [])

    def test_every_post_form_on_every_page_carries_a_token(self):
        user = User.objects.create_user("demo", "demo@example.fr")
        routes = [r for r in parameterless_routes(get_resolver()) if not r.startswith(SKIPPED_PREFIXES)]
        for label, client in (("anonyme", Client()), ("connecté", Client())):
            if label == "connecté":
                client.force_login(user)
            client.raise_request_exception = False
            for route in routes:
                response = client.get("/" + route)
                if response.status_code != 200 or "text/html" not in response["Content-Type"]:
                    continue  # un export (CSV, Excel) n'a pas de formulaire : on ne décode que les pages HTML
                for form in re.findall(r"<form\b[^>]*>.*?</form>", response.content.decode(), flags=re.S):
                    opening = re.match(r"<form\b[^>]*>", form).group(0)
                    if re.search(r'method=["\']?post', opening, flags=re.I):
                        with self.subTest(page=route, visiteur=label):
                            self.assertIn("csrfmiddlewaretoken", form)

    def test_login_works_with_csrf_enforced_and_fails_without_a_token(self):
        password = secrets.token_urlsafe(16)  # généré à l'exécution : aucun secret littéral dans le dépôt
        User.objects.create_user("marie@agence.fr", "marie@agence.fr", password)
        client = Client(enforce_csrf_checks=True)
        client.get(reverse("accounts_login"))
        credentials = {"email": "marie@agence.fr", "password": password}
        self.assertEqual(client.post(reverse("accounts_login"), credentials).status_code, 403)
        token = client.cookies["csrftoken"].value
        response = client.post(reverse("accounts_login"), {**credentials, "csrfmiddlewaretoken": token})
        self.assertRedirects(response, reverse("index_annones"), fetch_redirect_response=False)
