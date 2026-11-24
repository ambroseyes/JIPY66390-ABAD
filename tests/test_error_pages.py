"""SEC-13 : pages d'erreur lisibles, en français, sans aucune information technique.

Avant : « Not Found » brut, refus de droits en texte brut, aucune page d'erreur serveur soignée.
"""
from unittest import mock

from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.template.loader import render_to_string
from django.test import TestCase
from django.urls import reverse

from core.models import Membre, Role


class ErrorPagesTests(TestCase):
    def setUp(self):
        self.client.raise_request_exception = False

    def login(self, role=Role.GERANT):
        user = User.objects.create_user("alice", "alice@agence.fr")
        Membre.objects.filter(user=user).update(role=role)
        self.client.force_login(user)
        return user

    # --- 404 ---------------------------------------------------------------------------------------------
    def test_an_unknown_page_gives_a_friendly_404(self):
        response = self.client.get("/XXL-IMMO/cette-page-n-existe-pas/")
        self.assertEqual(response.status_code, 404)
        self.assertContains(response, "Page introuvable", status_code=404)
        self.assertContains(response, 'lang="fr"', status_code=404)

    def test_the_404_never_echoes_the_requested_address(self):
        marker = "marqueur-xss-abad"
        response = self.client.get(f"/XXL-IMMO/{marker}<script>alert(1)</script>/")
        self.assertEqual(response.status_code, 404)
        self.assertNotContains(response, marker, status_code=404)
        self.assertNotContains(response, "<script>alert", status_code=404)

    def test_the_404_reveals_no_technical_detail(self):
        body = self.client.get("/inconnu/").content.decode().lower()
        for leak in ("urlconf", "traceback", "django", "debug", "path_info"):
            self.assertNotIn(leak, body)

    def test_a_signed_in_user_keeps_the_application_menu_on_a_404(self):
        self.login()
        self.assertContains(self.client.get("/XXL-IMMO/inconnu/"), reverse("index_annones"), status_code=404)

    # --- 403 ---------------------------------------------------------------------------------------------
    def test_a_denied_permission_gives_a_friendly_403(self):
        self.login()
        # Un message interne : la page ne doit jamais le montrer (Django le place dans le contexte sous « exception »).
        with mock.patch("annonces.views.construire_accueil", side_effect=PermissionDenied("detail-interne-403")):
            response = self.client.get(reverse("index_annones"))
        self.assertContains(response, "Accès refusé", status_code=403)
        self.assertNotContains(response, "detail-interne-403", status_code=403)

    def test_a_role_refusal_is_an_html_page_with_the_explanation(self):
        self.login(Role.LECTURE_SEULE)
        response = self.client.post(reverse("add_classe_comptable"), {"designation": "X"})
        self.assertEqual(response.status_code, 403)
        self.assertIn("text/html", response["Content-Type"])
        self.assertContains(response, "Accès refusé", status_code=403)
        self.assertContains(response, "lecture seule", status_code=403)

    def test_the_team_page_refusal_is_an_html_page(self):
        self.login(Role.COLLABORATEUR)
        response = self.client.get(reverse("equipe_membres"))
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, "Accès refusé", status_code=403)
        self.assertContains(response, "gérant", status_code=403)

    def test_the_manager_only_deletion_refusal_is_an_html_page(self):
        self.login(Role.COLLABORATEUR)
        response = self.client.get(reverse("supprimer_classe_comptable", args=[1]))
        self.assertEqual(response.status_code, 403)
        self.assertIn("text/html", response["Content-Type"])

    # --- 400 ---------------------------------------------------------------------------------------------
    def test_a_bad_request_gives_a_friendly_400_without_detail(self):
        response = self.client.get("/", HTTP_HOST="hote-non-autorise.example")
        self.assertEqual(response.status_code, 400)
        body = response.content.decode()
        self.assertIn("Requête invalide", body)
        self.assertNotIn("hote-non-autorise", body)
        self.assertNotIn("ALLOWED_HOSTS", body)

    # --- 500 ---------------------------------------------------------------------------------------------
    def test_a_server_error_gives_a_friendly_500_that_hides_the_cause(self):
        self.login()
        with mock.patch("annonces.views.construire_accueil", side_effect=RuntimeError("detail-interne-secret")), \
                self.assertLogs("django.request", level="ERROR"):
            response = self.client.get(reverse("index_annones"))
        self.assertEqual(response.status_code, 500)
        self.assertContains(response, "Une erreur est survenue", status_code=500)
        self.assertNotContains(response, "detail-interne-secret", status_code=500)
        self.assertNotContains(response, "Traceback", status_code=500)

    def test_the_500_and_400_pages_are_fully_standalone(self):
        """Rendues sans session et parfois base en panne : aucune balise de gabarit, donc rien à hériter ni à charger."""
        from pathlib import Path
        from django.conf import settings
        for name, expected in (("500.html", "Une erreur est survenue"), ("400.html", "Requête invalide")):
            with self.subTest(page=name):
                source = (Path(settings.BASE_DIR) / "templates" / name).read_text(encoding="utf-8")
                self.assertNotIn("{%", source)
                self.assertNotIn("{{", source)
                self.assertIn(expected, render_to_string(name))
