"""SEC-02 (mots de passe) : longueur, validateurs, choix du hacheur (Argon2id optionnel), chemins de création, fuites."""
import ast
import contextlib
import importlib.util
import logging
import secrets
import unittest
from pathlib import Path
from unittest import mock

from django.contrib.auth.hashers import (
    check_password,
)
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core import mail
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse

from src.reglages_mots_de_passe import hacheurs_depuis_env

RACINE = Path(__file__).resolve().parent.parent
ARGON2 = importlib.util.find_spec("argon2") is not None

HACHEURS_ARGON2 = tuple(hacheurs_depuis_env({"DJANGO_PASSWORD_HASHER": "argon2"}, argon2_disponible=True)) if ARGON2 else ()


def _aleatoire(n=14):
    return "Kp4!" + secrets.token_urlsafe(n)


class ValidateursTests(TestCase):
    def test_eleven_characters_are_refused_and_twelve_accepted(self):
        with self.assertRaises(ValidationError):
            validate_password("Qz!9xKw2#aB")                      # 11 caractères, ni courant ni numérique
        validate_password("Qz!9xKw2#aBc")                        # 12

    def test_a_common_password_is_refused_even_when_long_enough(self):
        with self.assertRaises(ValidationError):
            validate_password("password1234")

    def test_a_numeric_password_is_refused(self):
        with self.assertRaises(ValidationError):
            validate_password("739481562048")

    def test_a_password_close_to_the_email_is_refused(self):
        utilisateur = User(username="jeanne.martin@exemple.test", email="jeanne.martin@exemple.test")
        with self.assertRaises(ValidationError):
            validate_password("jeanne.martin@exemple", user=utilisateur)

    def test_sixty_four_characters_are_allowed_and_more_than_one_hundred_twenty_eight_refused(self):
        validate_password("Aq7" + "x" * 61)
        with self.assertRaises(ValidationError):
            validate_password("Aq7" + "x" * 126)                # 129

    def test_spaces_and_unicode_are_allowed(self):
        validate_password("une phrase de passe très longue éàç")


class FuitesTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_the_login_and_register_views_declare_their_password_fields_sensitive(self):
        from django.views.debug import SafeExceptionReporterFilter

        from accounts import views
        requete = RequestFactory().post("/", {"password": "p", "password2": "p", "email": "a@b.fr"})
        reponses = []
        for vue in (views.accounts_login, views.AccountsRegisterParticulier.as_view()):
            with contextlib.suppress(Exception):       # la vue peut échouer sans session : seule la déclaration nous intéresse
                vue(requete)
            variables = getattr(requete, "sensitive_post_parameters", None)
            reponses.append(variables)
            requete = RequestFactory().post("/", {"password": "p", "password2": "p", "email": "a@b.fr"})
        for variables in reponses:
            self.assertTrue(variables == "__ALL__" or {"password", "password2"} <= set(variables), variables)
        del SafeExceptionReporterFilter

    def test_no_flow_writes_the_password_in_logs_or_mails(self):
        secret = _aleatoire(20)
        User.objects.create_user("t@exemple.test", "t@exemple.test", secret)
        with self.assertLogs(level=logging.DEBUG) as journal:
            logging.getLogger("sentinelle").warning("amorce")
            self.client.post(reverse("accounts_login"), {"email": "t@exemple.test", "password": secret + "x"})
            self.client.post(reverse("accounts_login"), {"email": "t@exemple.test", "password": secret})
            self.client.post(reverse("password_reset"), {"email": "t@exemple.test"})
        self.assertNotIn(secret, "\n".join(journal.output))
        self.assertTrue(all(secret not in m.body for m in mail.outbox))


class ChoixDuHacheurTests(unittest.TestCase):
    def test_default_keeps_pbkdf2_first_and_old_hashes_readable(self):
        liste = hacheurs_depuis_env({}, argon2_disponible=False)
        self.assertEqual(liste[0], "django.contrib.auth.hashers.PBKDF2PasswordHasher")
        self.assertIn("django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher", liste)

    def test_argon2_requested_and_available_comes_first_and_keeps_pbkdf2_for_migration(self):
        liste = hacheurs_depuis_env({"DJANGO_PASSWORD_HASHER": "argon2"}, argon2_disponible=True)
        self.assertEqual(liste[0], "django.contrib.auth.hashers.Argon2PasswordHasher")
        self.assertIn("django.contrib.auth.hashers.PBKDF2PasswordHasher", liste)

    def test_argon2_requested_but_missing_stops_startup_instead_of_falling_back_silently(self):
        with self.assertRaises(RuntimeError):
            hacheurs_depuis_env({"DJANGO_PASSWORD_HASHER": "argon2"}, argon2_disponible=False)

    def test_an_unknown_value_is_refused(self):
        with self.assertRaises(RuntimeError):
            hacheurs_depuis_env({"DJANGO_PASSWORD_HASHER": "md5"}, argon2_disponible=True)


@unittest.skipUnless(ARGON2, "argon2-cffi absent de l'environnement : dépendance non installée (décision à prendre)")
class Argon2BoutEnBoutTests(TestCase):
    HACHEURS = HACHEURS_ARGON2

    def test_a_pbkdf2_hash_is_upgraded_to_argon2_at_login(self):
        mot = _aleatoire()
        utilisateur = User.objects.create_user("m@exemple.test", "m@exemple.test", mot)
        self.assertTrue(utilisateur.password.startswith("pbkdf2_sha256$"))
        with override_settings(PASSWORD_HASHERS=self.HACHEURS):
            self.assertTrue(self.client.login(username="m@exemple.test", password=mot))
        utilisateur.refresh_from_db()
        self.assertTrue(utilisateur.password.startswith("argon2$argon2id$"), utilisateur.password[:20])
        self.assertTrue(check_password(mot, utilisateur.password))

    def test_failures_cost_the_same_number_of_hashes_whatever_the_account(self):
        mot = _aleatoire()
        User.objects.create_user("n@exemple.test", "n@exemple.test", mot)
        import argon2
        from django.contrib.auth import authenticate
        compte = []
        verifier_reel, hacher_reel = argon2.PasswordHasher.verify, argon2.low_level.hash_secret

        def verifier(self, *a, **k):
            compte.append("verify")
            return verifier_reel(self, *a, **k)

        def hacher(*a, **k):
            compte.append("hash")
            return hacher_reel(*a, **k)

        mesures = {}
        with override_settings(PASSWORD_HASHERS=self.HACHEURS), mock.patch.object(argon2.PasswordHasher, "verify", verifier), \
                mock.patch.object(argon2.low_level, "hash_secret", hacher):
            # le compte connu a un hachage Argon2 (créé sous ce réglage) ; l'inconnu passe par le hachage factice
            connu = User.objects.get(username="n@exemple.test")
            connu.set_password(mot)
            connu.save()
            for nom, ident in (("connu", "n@exemple.test"), ("inconnu", "z@exemple.test")):
                compte.clear()
                authenticate(None, username=ident, password=_aleatoire())
                mesures[nom] = len(compte)
        self.assertEqual(mesures["connu"], mesures["inconnu"])


class ChemindeCreationTests(unittest.TestCase):
    """Garde statique : aucun code applicatif n'écrit un mot de passe sans le hacher (`set_password`, `create_user`, `make_password`)."""

    EXCLUS = frozenset({".venv", "tests", "migrations", "node_modules", "docs", "XXL-LOCKIMMO_UI_Premium_V2", "scripts", "staticfiles", ".claude"})

    def _fichiers(self):
        for chemin in RACINE.rglob("*.py"):
            if not (set(chemin.relative_to(RACINE).parts) & self.EXCLUS):
                yield chemin

    def test_no_code_assigns_a_raw_value_to_a_password_field(self):
        fautifs = []
        for chemin in self._fichiers():
            arbre = ast.parse(chemin.read_text(encoding="utf-8"))
            for noeud in ast.walk(arbre):
                cibles = noeud.targets if isinstance(noeud, ast.Assign) else []
                for cible in cibles:
                    if isinstance(cible, ast.Attribute) and cible.attr == "password" and not (
                            isinstance(noeud.value, ast.Call) and "make_password" in ast.dump(noeud.value)):
                        fautifs.append(f"{chemin.relative_to(RACINE)}:{noeud.lineno}")
        self.assertEqual(fautifs, [], "mot de passe affecté sans hachage")

    def test_no_user_is_created_with_a_password_keyword_outside_create_user(self):
        fautifs = []
        for chemin in self._fichiers():
            for noeud in ast.walk(ast.parse(chemin.read_text(encoding="utf-8"))):
                est_creation = isinstance(noeud, ast.Call) and getattr(noeud.func, "attr", "") in {"create", "get_or_create", "update_or_create", "bulk_create"}
                if est_creation and any(k.arg == "password" for k in noeud.keywords):
                    fautifs.append(f"{chemin.relative_to(RACINE)}:{noeud.lineno}")
        self.assertEqual(fautifs, [])
