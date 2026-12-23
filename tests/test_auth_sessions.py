"""SEC-10 (sessions et cookies) : durées par défaut, durée absolue, comptes d'administration, cookies, rotation, révocation."""
import os
import secrets
import subprocess
import sys
from unittest import mock

from django.conf import settings
from django.contrib.auth.models import User
from django.contrib.sessions.backends.db import SessionStore
from django.core.cache import cache
from django.test import Client, TestCase, override_settings
from django.urls import reverse

T0 = 2_000_000.0
ADRESSE = "membre@agence.test"


def _instant(valeur):
    return mock.patch("src.middleware_inactivite.time.time", return_value=valeur)


class Base(TestCase):
    def setUp(self):
        cache.clear()
        self.mot_de_passe = "Sx7!" + secrets.token_urlsafe(14)
        self.user = User.objects.create_user(ADRESSE, ADRESSE, self.mot_de_passe)

    def connecter(self, client=None, a=T0):
        client = client or self.client
        with _instant(a):
            self.assertTrue(client.login(username=ADRESSE, password=self.mot_de_passe))
            client.get(reverse("accounts_mon_compte"))
        return client

    def acces(self, instant, client=None):
        with _instant(instant):
            return (client or self.client).get(reverse("accounts_mon_compte"))


class ValeursParDefautTests(TestCase):
    def test_defaults_follow_the_proposal(self):
        self.assertEqual(settings.SESSION_INACTIVITE_SECONDES, 1800)
        self.assertEqual(settings.SESSION_INACTIVITE_ADMIN_SECONDES, 900)
        self.assertEqual(settings.SESSION_DUREE_ABSOLUE_SECONDES, 43200)
        self.assertEqual(settings.SESSION_COOKIE_AGE, 43200)

    def test_the_cookie_flags_are_explicit(self):
        self.assertTrue(settings.SESSION_COOKIE_HTTPONLY)
        self.assertIn(settings.SESSION_COOKIE_SAMESITE, ("Lax", "Strict"))
        self.assertIn(settings.CSRF_COOKIE_SAMESITE, ("Lax", "Strict"))

    def test_production_settings_make_cookies_secure(self):
        env = {**os.environ, "DJANGO_DEBUG": "false", "DJANGO_SECRET_KEY": secrets.token_urlsafe(40), "DJANGO_ALLOWED_HOSTS": "app.exemple.test", "DJANGO_DOMAINE_PUBLIC": "app.exemple.test",
               "DJANGO_DATABASE_URL": "sqlite:///:memory:", "DJANGO_SSL_REDIRECT": "false", "DJANGO_SESSION_INACTIVITE_SECONDES": "",
               "DJANGO_SETTINGS_MODULE": "src.settings"}
        code = ("import django.conf as c; s=c.settings; print(s.SESSION_COOKIE_SECURE, s.CSRF_COOKIE_SECURE, s.SESSION_COOKIE_HTTPONLY, "
                "s.SESSION_COOKIE_SAMESITE, s.SESSION_INACTIVITE_SECONDES, s.SESSION_COOKIE_AGE)")
        sortie = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, check=False, cwd=str(settings.BASE_DIR))
        self.assertEqual(sortie.returncode, 0, sortie.stderr[-400:])
        self.assertEqual(sortie.stdout.split(), ["True", "True", "True", "Lax", "1800", "43200"])

    def test_the_login_response_sets_the_cookie_flags(self):
        user = User.objects.create_user(ADRESSE, ADRESSE, "Ab1!" + secrets.token_urlsafe(12))
        del user
        client = Client()
        reponse = client.get(reverse("accounts_login"))
        cookie = reponse.cookies.get("csrftoken")
        self.assertIsNotNone(cookie)
        self.assertEqual(cookie["samesite"], settings.CSRF_COOKIE_SAMESITE)


class DureeAbsolueTests(Base):
    def test_activity_does_not_extend_the_session_beyond_the_absolute_limit(self):
        self.connecter()
        for minutes in range(10, 12 * 60, 10):                                       # une requête toutes les 10 minutes pendant 12 h
            self.assertEqual(self.acces(T0 + minutes * 60).status_code, 200)
        reponse = self.acces(T0 + 12 * 3600 + 60)
        self.assertEqual(reponse.status_code, 302)
        self.assertNotIn("_auth_user_id", self.client.session)

    @override_settings(SESSION_DUREE_ABSOLUE_SECONDES=0, SESSION_INACTIVITE_SECONDES=0)
    def test_zero_disables_the_absolute_limit(self):
        self.connecter()
        self.assertEqual(self.acces(T0 + 30 * 24 * 3600).status_code, 200)

    def test_a_new_login_starts_a_new_absolute_period(self):
        self.connecter()
        self.client.post(reverse("accounts_logout"))
        self.connecter(a=T0 + 11 * 3600)
        self.assertEqual(self.acces(T0 + 11 * 3600 + 1200).status_code, 200)


class InactiviteTests(Base):
    def test_thirty_minutes_idle_ends_an_ordinary_session(self):
        self.connecter()
        self.assertEqual(self.acces(T0 + 1700).status_code, 200)
        self.assertEqual(self.acces(T0 + 1700 + 1801).status_code, 302)

    def test_fifteen_minutes_idle_ends_an_administration_session(self):
        User.objects.filter(pk=self.user.pk).update(is_staff=True)
        self.connecter()
        reponse = self.acces(T0 + 901)
        self.assertEqual(reponse.status_code, 302)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_an_administration_session_survives_within_fifteen_minutes(self):
        User.objects.filter(pk=self.user.pk).update(is_staff=True)
        self.connecter()
        self.assertEqual(self.acces(T0 + 800).status_code, 200)

    def test_a_superuser_is_treated_as_administration(self):
        User.objects.filter(pk=self.user.pk).update(is_superuser=True)
        self.connecter()
        self.assertEqual(self.acces(T0 + 901).status_code, 302)


class RotationEtRevocationTests(Base):
    def test_login_replaces_the_session_key_and_the_old_key_is_dead(self):
        anonyme = self.client.get(reverse("accounts_login"))
        ancienne = self.client.session.session_key or anonyme.cookies.get("sessionid", mock.Mock(value=None)).value
        session = self.client.session
        session["fixee"] = "x"
        session.save()
        ancienne = session.session_key
        self.assertTrue(self.client.login(username=ADRESSE, password=self.mot_de_passe))
        self.assertNotEqual(self.client.session.session_key, ancienne)
        attaquant = Client()
        attaquant.cookies[settings.SESSION_COOKIE_NAME] = ancienne
        self.assertEqual(attaquant.get(reverse("accounts_mon_compte")).status_code, 302)

    def test_logout_deletes_the_session_on_the_server(self):
        self.connecter()
        cle = self.client.session.session_key
        self.client.post(reverse("accounts_logout"))
        self.assertFalse(SessionStore(session_key=cle).exists(cle))

    def test_a_password_change_closes_other_sessions(self):
        autre = self.connecter(Client())
        self.user.set_password("Nw3!" + secrets.token_urlsafe(14))
        self.user.save()
        self.assertEqual(autre.get(reverse("accounts_mon_compte")).status_code, 302)

    def test_a_deactivated_account_loses_its_session_immediately(self):
        autre = self.connecter(Client())
        User.objects.filter(pk=self.user.pk).update(is_active=False)
        self.assertEqual(autre.get(reverse("accounts_mon_compte")).status_code, 302)

    def test_a_deactivated_account_cannot_log_in(self):
        User.objects.filter(pk=self.user.pk).update(is_active=False)
        reponse = Client().post(reverse("accounts_login"), {"email": ADRESSE, "password": self.mot_de_passe})
        self.assertEqual(reponse.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)
