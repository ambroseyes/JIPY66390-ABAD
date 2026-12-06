"""Aucune page sans paramètre ne doit planter pour un utilisateur connecté."""
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import URLPattern, URLResolver, get_resolver
from tests.juridique import cgu_publiee, donnees_acceptation

# Erreur 500 connue avant ce correctif (appel interne attendant un paramètre) : à corriger séparément.
KNOWN_BROKEN = set()
SKIPPED_PREFIXES = ("admin", "static", "media", "logout")


def parameterless_routes(resolver, prefix=""):
    for pattern in resolver.url_patterns:
        route = prefix + str(pattern.pattern)
        if isinstance(pattern, URLResolver):
            yield from parameterless_routes(pattern, route)
        elif isinstance(pattern, URLPattern) and "<" not in route and "(?P" not in route:
            yield route


class PagesSmokeTests(TestCase):
    def test_no_page_crashes_for_a_logged_in_user(self):
        cgu_publiee()                       # sans CGU publiée, les pages d'inscription répondent 503 (fermées)
        user = User.objects.create_user("demo", "demo@example.fr")
        self.client.raise_request_exception = False  # une page cassée doit être signalée, pas interrompre le parcours
        self.client.force_login(user)
        routes = [r for r in parameterless_routes(get_resolver()) if not r.startswith(SKIPPED_PREFIXES)]
        self.assertGreater(len(routes), 40, "le parcours doit couvrir l'ensemble des pages")
        for route in routes:
            with self.subTest(route=route):
                response = self.client.get("/" + route)
                if route in KNOWN_BROKEN:
                    continue
                self.assertLess(response.status_code, 500, f"{route} renvoie {response.status_code}")
