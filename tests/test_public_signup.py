"""Décision n° 1 : l'inscription publique est un réglage, FERMÉE par défaut en production, ouverte en démonstration.

Une inscription ouverte crée pour n'importe qui une agence vide : acceptable sur une plateforme de démonstration à données
fictives, pas sur une installation réelle. Fermée, les quatre pages d'inscription n'existent plus (404) et le lien de la
page de connexion disparaît ; la connexion et la création de comptes par invitation ne changent pas.
"""
import secrets
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse
from tests.juridique import cgu_publiee, donnees_acceptation

ROOT = Path(__file__).resolve().parent.parent
REGISTRATION_ROUTES = ("accounts_register_index", "accounts_register_particulier", "accounts_register_pro",
                       "accounts_register_entrep")
STRONG = "Zx9!vK2#pQ7wLm4"  # noqa: S105 - mot de passe de test, aucun secret
PARTICULIER = {"nom": "Dupont", "prenom": "Jean", "email": "jean@exemple.test", "password": STRONG, "password2": STRONG,
               "adresse": "1 rue de l'Exemple", "code_postal": "75000", "cplt_adresse": "", "numero_tel1": "+33612345678",
               "numero_tel2": "+33698765432", "actived": "on"}
LINK_TEXT = "Pas encore de compte"


@override_settings(PUBLIC_SIGNUP=False)
class ClosedSignupTests(TestCase):
    def setUp(self):
        self.client.raise_request_exception = False

    def test_every_registration_page_is_gone_for_a_visitor(self):
        for name in REGISTRATION_ROUTES:
            with self.subTest(route=name):
                self.assertEqual(self.client.get(reverse(name)).status_code, 404)

    def test_posting_a_registration_creates_nothing(self):
        for name in REGISTRATION_ROUTES[1:]:
            with self.subTest(route=name):
                self.assertEqual(self.client.post(reverse(name), PARTICULIER).status_code, 404)
        self.assertFalse(User.objects.exists())

    def test_the_login_page_no_longer_offers_registration(self):
        page = self.client.get(reverse("accounts_login"))
        self.assertEqual(page.status_code, 200)
        self.assertNotContains(page, LINK_TEXT)
        self.assertNotContains(page, reverse("accounts_register_index"))

    def test_an_existing_account_can_still_log_in(self):
        User.objects.create_user("alice", "alice@agence-a.fr", STRONG)
        response = self.client.post(reverse("accounts_login"), {"email": "alice@agence-a.fr", "password": STRONG})
        self.assertEqual(response.status_code, 302)


@override_settings(PUBLIC_SIGNUP=True)
class OpenSignupTests(TestCase):
    def setUp(self):
        self.cgu = cgu_publiee()                 # sans CGU publiée, l'inscription est fermée (voir test_acceptation_juridique)

    def test_every_registration_page_is_available(self):
        for name in REGISTRATION_ROUTES:
            with self.subTest(route=name):
                self.assertEqual(self.client.get(reverse(name)).status_code, 200)

    def test_a_registration_works(self):
        self.assertEqual(self.client.post(reverse("accounts_register_particulier"), {**PARTICULIER, **donnees_acceptation(self.cgu)}).status_code, 302)
        self.assertTrue(User.objects.filter(email="jean@exemple.test").exists())

    def test_the_login_page_offers_registration(self):
        self.assertContains(self.client.get(reverse("accounts_login")), LINK_TEXT)


READ = "import json, src.settings as s; print(json.dumps(s.PUBLIC_SIGNUP))"


def public_signup_for(env):
    """Valeur du réglage dans un interpréteur séparé (les réglages sont lus à l'import), environnement entièrement contrôlé."""
    full = {"PATH": os.environ.get("PATH", ""), "PYTHONPATH": str(ROOT), **env}
    done = subprocess.run([sys.executable, "-c", READ], env=full, cwd=ROOT, capture_output=True, text=True)  # noqa: S603 - arguments internes fixes, sans shell
    return done


PROD = {"DJANGO_DEBUG": "false", "DJANGO_SECRET_KEY": secrets.token_urlsafe(60), "DJANGO_SQLITE_PATH": "/srv/donnees/base.sqlite3", "DJANGO_ALLOWED_HOSTS": "exemple.test"}


class SignupSettingDefaultsTests(unittest.TestCase):
    def _value(self, env):
        done = public_signup_for(env)
        self.assertEqual(done.returncode, 0, done.stderr[-300:])
        return json.loads(done.stdout.strip().splitlines()[-1])

    def test_closed_by_default_in_production(self):
        self.assertIs(self._value(PROD), False)

    def test_open_by_default_in_demonstration_mode(self):
        self.assertIs(self._value({**PROD, "DJANGO_DEMO_MODE": "true"}), True)

    def test_open_by_default_in_local_development(self):
        self.assertIs(self._value({"DJANGO_DEBUG": "true"}), True)

    def test_the_variable_overrides_each_default(self):
        self.assertIs(self._value({**PROD, "DJANGO_PUBLIC_SIGNUP": "true"}), True)
        self.assertIs(self._value({**PROD, "DJANGO_DEMO_MODE": "true", "DJANGO_PUBLIC_SIGNUP": "false"}), False)

    def test_a_value_that_is_not_true_or_false_stops_the_start(self):
        done = public_signup_for({**PROD, "DJANGO_PUBLIC_SIGNUP": "oui"})
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("DJANGO_PUBLIC_SIGNUP", done.stderr)
