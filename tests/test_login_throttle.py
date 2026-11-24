"""Les tentatives de connexion échouées sont limitées (audit S5, force brute)."""
import secrets
from unittest import mock

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

MAX_FAILURES = 5


class LoginThrottleTests(TestCase):
    def setUp(self):
        cache.clear()
        self.password = secrets.token_urlsafe(16)
        self.user = User.objects.create_user("marie@agence.fr", "marie@agence.fr", self.password)
        self.url = reverse("accounts_login")

    def _attempt(self, password, email="marie@agence.fr", **extra):
        return self.client.post(self.url, {"email": email, "password": password}, **extra)

    def _is_logged_in(self):
        return "_auth_user_id" in self.client.session

    def test_correct_password_still_works_below_the_limit(self):
        for _ in range(MAX_FAILURES - 1):
            self._attempt("faux-" + secrets.token_hex(4))
        self.assertEqual(self._attempt(self.password).status_code, 302)
        self.assertTrue(self._is_logged_in())

    def test_account_is_locked_after_too_many_failures_even_with_the_right_password(self):
        for _ in range(MAX_FAILURES):
            self._attempt("faux-" + secrets.token_hex(4))
        response = self._attempt(self.password)
        self.assertEqual(response.status_code, 429)
        self.assertFalse(self._is_logged_in())

    def test_a_success_resets_the_counter(self):
        for _ in range(MAX_FAILURES - 1):
            self._attempt("faux-" + secrets.token_hex(4))
        self._attempt(self.password)
        self.client.logout()
        for _ in range(MAX_FAILURES - 1):
            self._attempt("faux-" + secrets.token_hex(4))
        self.assertEqual(self._attempt(self.password).status_code, 302)

    def test_lock_does_not_leak_whether_the_account_exists(self):
        for _ in range(MAX_FAILURES):
            self._attempt("x" + secrets.token_hex(4), email="inconnu@nulle-part.fr")
        self.assertEqual(self._attempt("y", email="inconnu@nulle-part.fr").status_code, 429)

    def test_another_address_is_not_locked_by_failures_from_a_different_ip(self):
        for _ in range(MAX_FAILURES):
            self._attempt("faux-" + secrets.token_hex(4), REMOTE_ADDR="203.0.113.5")
        self.assertEqual(self._attempt(self.password, REMOTE_ADDR="198.51.100.7").status_code, 302)


class CacheOutageTests(TestCase):
    """Si le cache est indisponible, la connexion continue de fonctionner (échec ouvert) et l'erreur est journalisée."""

    def setUp(self):
        self.password = secrets.token_urlsafe(16)
        User.objects.create_user("marie@agence.fr", "marie@agence.fr", self.password)

    def _outage(self):
        return mock.patch("django.core.cache.cache.get", side_effect=ConnectionError("cache hors service")), \
               mock.patch("django.core.cache.cache.add", side_effect=ConnectionError("cache hors service")), \
               mock.patch("django.core.cache.cache.delete", side_effect=ConnectionError("cache hors service"))

    def test_login_works_when_the_cache_is_down(self):
        get, add, delete = self._outage()
        with get, add, delete, self.assertLogs("accounts.login_throttle", level="ERROR"):
            response = self.client.post(reverse("accounts_login"),
                                        {"email": "marie@agence.fr", "password": self.password})
        self.assertEqual(response.status_code, 302)

    def test_a_failed_login_does_not_crash_when_the_cache_is_down(self):
        get, add, delete = self._outage()
        with get, add, delete, self.assertLogs("accounts.login_throttle", level="ERROR"):
            response = self.client.post(reverse("accounts_login"),
                                        {"email": "marie@agence.fr", "password": "faux-" + secrets.token_hex(4)})
        self.assertEqual(response.status_code, 200)
