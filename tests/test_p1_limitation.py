"""P1 — limitation de débit des routes d'identités et du transfert de propriété (par adresse, ou par compte quand il est connu)."""
import secrets
from unittest import mock

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from identites import limitation
from tests.support_identites import environnement


class LimitationTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        patcher = environnement()
        patcher.start()
        self.addCleanup(patcher.stop)

    def _saturer(self, requete, maximum):
        for _ in range(maximum):
            self.assertNotEqual(requete().status_code, 429)
        return requete()

    def test_the_provider_start_route_is_limited_then_answers_429_with_a_readable_message(self):
        url = reverse("identites_connexion", args=["google"])
        reponse = self._saturer(lambda: self.client.get(url), limitation.LIMITE_ENTREE)
        self.assertEqual(reponse.status_code, 429)
        self.assertContains(reponse, "Trop de tentatives", status_code=429)

    def test_the_provider_return_route_is_limited(self):
        url = reverse("identites_retour", args=["google"])
        reponse = self._saturer(lambda: self.client.get(url), limitation.LIMITE_RETOUR)
        self.assertEqual(reponse.status_code, 429)

    def test_the_signup_confirmation_route_is_limited(self):
        url = reverse("identites_inscription")
        reponse = self._saturer(lambda: self.client.get(url), limitation.LIMITE_ENTREE)
        self.assertEqual(reponse.status_code, 429)

    def test_a_limited_address_does_not_block_another_one(self):
        url = reverse("identites_connexion", args=["google"])
        self._saturer(lambda: self.client.get(url, REMOTE_ADDR="203.0.113.5"), limitation.LIMITE_ENTREE)
        self.assertNotEqual(self.client.get(url, REMOTE_ADDR="203.0.113.6").status_code, 429)

    def test_the_counter_stores_no_address_in_clear(self):
        self.client.get(reverse("identites_connexion", args=["google"]), REMOTE_ADDR="203.0.113.77")
        cles = " ".join(str(k) for k in getattr(cache, "_cache", {}).keys())
        self.assertNotIn("203.0.113.77", cles)

    def test_a_cache_failure_suspends_the_limit_instead_of_blocking_everyone(self):
        with mock.patch.object(cache, "add", side_effect=RuntimeError("cache en panne")):
            reponse = self.client.get(reverse("identites_connexion", args=["google"]))
        self.assertEqual(reponse.status_code, 302)

    def test_ownership_transfer_is_limited_per_account(self):
        mot_de_passe = "Zx9!" + secrets.token_urlsafe(12)
        user = User.objects.create_user("gerant@exemple.test", "gerant@exemple.test", mot_de_passe)
        self.client.force_login(user)
        url = reverse("comptes_transferer")
        reponse = self._saturer(lambda: self.client.post(url, {"membre_id": 0, "mot_de_passe": "x"}), limitation.LIMITE_TRANSFERT)
        self.assertEqual(reponse.status_code, 429)
