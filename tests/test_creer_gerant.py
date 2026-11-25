"""Décision n° 2 : le premier gérant d'une installation réelle se crée par une commande, sans mot de passe en clair.

Avec l'inscription publique fermée, personne ne peut créer la première agence. `createsuperuser` crée un compte
d'administration sans agence, pas un gérant. La commande `creer_gerant` crée le compte (mot de passe inutilisable) et son
agence, et affiche UN lien d'activation à usage unique : la personne choisit elle-même son mot de passe, qui ne passe jamais
par la ligne de commande, l'environnement ni un fichier.
"""
from io import StringIO
from unittest import mock
from urllib.parse import urlsplit

from django.contrib.auth.models import User
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from django.urls import reverse

from audit.models import Action, AuditEvent
from core.models import Membre, Organisation, Role

EMAIL = "Gerant@Agence-Exemple.test"
NEW_PASSWORD = "Zx9!vK2#pQ7wLm4"  # noqa: S105 - mot de passe de test, aucun secret
BASE_URL = "https://immo.exemple.test"
RESET_ROUTE = "/reinitialiser-mot-de-passe/"


def run(*args, **options):
    out = StringIO()
    call_command("creer_gerant", *args, stdout=out, stderr=StringIO(), **options)
    return out.getvalue()


def activation_link(text):
    lines = [ligne.strip() for ligne in text.splitlines() if RESET_ROUTE in ligne]
    assert len(lines) == 1, text
    return lines[0]


@override_settings(PUBLIC_SIGNUP=False)
class CreateManagerCommandTests(TestCase):
    def test_creates_a_manager_with_his_own_agency_and_no_usable_password(self):
        run(email=EMAIL, agence="Agence Exemple")
        user = User.objects.get(email="gerant@agence-exemple.test")
        self.assertEqual(user.username, user.email)
        self.assertFalse(user.has_usable_password())
        membre = Membre.objects.get(user=user)
        self.assertEqual(membre.role, Role.GERANT)
        self.assertEqual(membre.organisation.nom, "Agence Exemple")
        self.assertEqual(Organisation.objects.count(), 1)

    def test_the_agency_keeps_its_default_name_without_the_option(self):
        run(email=EMAIL)
        self.assertEqual(Organisation.objects.count(), 1)
        self.assertTrue(Organisation.objects.get().nom)

    def test_the_command_has_no_way_to_receive_a_password(self):
        for option in ("--password", "--mot-de-passe", "--password2"):
            with self.subTest(option=option), self.assertRaises(CommandError):
                call_command("creer_gerant", "--email", EMAIL, option, "x", stdout=StringIO(), stderr=StringIO())
        self.assertFalse(User.objects.exists())

    def test_the_activation_link_lets_the_person_choose_a_password_and_log_in(self):
        link = activation_link(run(email=EMAIL, base_url=BASE_URL))
        self.assertTrue(link.startswith(BASE_URL + "/"))
        path = urlsplit(link).path
        page = self.client.get(path, follow=True)
        self.assertEqual(page.status_code, 200)
        set_url = page.redirect_chain[-1][0]
        done = self.client.post(set_url, {"new_password1": NEW_PASSWORD, "new_password2": NEW_PASSWORD})
        self.assertEqual(done.status_code, 302)
        login = self.client.post(reverse("accounts_login"), {"email": "gerant@agence-exemple.test", "password": NEW_PASSWORD})
        self.assertEqual(login.status_code, 302)

    def test_the_activation_link_works_once(self):
        link = activation_link(run(email=EMAIL, base_url=BASE_URL))
        path = urlsplit(link).path
        page = self.client.get(path, follow=True)
        self.client.post(page.redirect_chain[-1][0], {"new_password1": NEW_PASSWORD, "new_password2": NEW_PASSWORD})
        second = self.client.__class__().get(path, follow=True)
        self.assertNotIn("new_password1", second.content.decode())

    def test_a_weak_password_is_refused_at_activation(self):
        path = urlsplit(activation_link(run(email=EMAIL, base_url=BASE_URL))).path
        page = self.client.get(path, follow=True)
        response = self.client.post(page.redirect_chain[-1][0], {"new_password1": "12345678", "new_password2": "12345678"})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.get().has_usable_password())

    def test_without_a_base_url_only_the_path_is_shown(self):
        link = activation_link(run(email=EMAIL))
        self.assertTrue(link.startswith("/"))

    def test_a_base_url_without_https_is_refused_and_nothing_is_created(self):
        with self.assertRaises(CommandError):
            run(email=EMAIL, base_url="http://immo.exemple.test")
        self.assertFalse(User.objects.exists())

    def test_a_trailing_slash_on_the_base_url_does_not_double_up(self):
        link = activation_link(run(email=EMAIL, base_url=BASE_URL + "/"))
        self.assertNotIn("test//", link)

    def test_an_address_already_in_use_is_refused_whatever_its_case(self):
        User.objects.create_user("deja@agence.test", "deja@agence.test")
        before = (User.objects.count(), Organisation.objects.count())
        with self.assertRaises(CommandError):
            run(email="DEJA@agence.test")
        self.assertEqual((User.objects.count(), Organisation.objects.count()), before)

    def test_an_invalid_or_too_long_address_is_refused(self):
        for email in ("pas-une-adresse", "a@b", "", "x" * 150 + "@exemple.test", "deux@@exemple.test"):
            with self.subTest(email=email), self.assertRaises(CommandError):
                run(email=email)
        self.assertFalse(User.objects.exists())

    def test_the_event_is_recorded_without_the_address_or_the_link(self):
        output = run(email=EMAIL, base_url=BASE_URL)
        event = AuditEvent.objects.get(action=Action.GERANT_CREE)
        user = User.objects.get()
        self.assertEqual((event.objet_type, event.objet_id), ("utilisateur", str(user.pk)))
        token = urlsplit(activation_link(output)).path.rstrip("/").split("/")[-1]
        everything = repr(list(AuditEvent.objects.values()))
        self.assertNotIn("agence-exemple", everything.lower())
        self.assertNotIn(token, everything)

    def test_the_output_says_how_long_the_link_is_valid_and_to_send_it_safely(self):
        output = run(email=EMAIL)
        self.assertIn("jours", output)
        self.assertIn("canal sûr", output)

    def test_a_duplicate_created_between_the_check_and_the_creation_is_a_clear_error_not_a_traceback(self):
        User.objects.create_user("concurrent@agence.test", "concurrent@agence.test")
        before = (User.objects.count(), Organisation.objects.count(), AuditEvent.objects.count())
        with mock.patch("core.management.commands.creer_gerant.adresse_deja_utilisee", return_value=False), \
                self.assertLogs("core.management.commands.creer_gerant", level="ERROR"), \
                self.assertRaises(CommandError) as raised:
            run(email="concurrent@agence.test")
        self.assertIn("existe déjà", str(raised.exception))
        self.assertEqual((User.objects.count(), Organisation.objects.count(), AuditEvent.objects.count()), before)

    def test_two_runs_with_the_same_address_create_one_account(self):
        run(email=EMAIL)
        with self.assertRaises(CommandError):
            run(email=EMAIL)
        self.assertEqual(User.objects.count(), 1)
