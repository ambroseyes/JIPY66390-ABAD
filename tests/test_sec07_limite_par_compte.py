"""SEC-07 : plafond par compte visé, indépendant de l'adresse du client (fenêtre glissante, jamais permanent, sans énumération, sans adresse en clair)."""
import secrets
from unittest import mock

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.utility import login_throttle
from identites import limitation

LIMITE = 4


def _adresse_ip(n: int) -> str:
    return f"203.0.113.{n}"


@override_settings(IDENTITES_LIMITE_COMPTE=LIMITE, IDENTITES_FENETRE_COMPTE=3600)
class LimiteParCompteTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.mot_de_passe = secrets.token_urlsafe(16)
        User.objects.create_user("cible@agence.fr", "cible@agence.fr", self.mot_de_passe)
        self.url = reverse("accounts_login")

    def _essai(self, email, mot_de_passe, ip):
        return self.client.post(self.url, {"email": email, "password": mot_de_passe}, REMOTE_ADDR=ip)

    def _echecs_depuis_des_adresses_differentes(self, email, combien=LIMITE):
        for n in range(combien):
            self.assertEqual(self._essai(email, "faux-" + secrets.token_hex(4), _adresse_ip(n + 1)).status_code, 200)

    def test_changing_address_does_not_bypass_the_ceiling_on_the_targeted_account(self):
        self._echecs_depuis_des_adresses_differentes("cible@agence.fr")
        reponse = self._essai("cible@agence.fr", self.mot_de_passe, _adresse_ip(200))
        self.assertEqual(reponse.status_code, 429)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_the_ceiling_ignores_case_and_surrounding_spaces_of_the_identifier(self):
        self._echecs_depuis_des_adresses_differentes("Cible@Agence.fr ")
        self.assertEqual(self._essai("cible@agence.fr", self.mot_de_passe, _adresse_ip(201)).status_code, 429)

    def test_an_unknown_account_is_limited_exactly_like_an_existing_one(self):
        self._echecs_depuis_des_adresses_differentes("fantome@agence.fr")
        self._echecs_depuis_des_adresses_differentes("cible@agence.fr")
        inconnu = self._essai("fantome@agence.fr", "x" * 12, _adresse_ip(202))
        connu = self._essai("cible@agence.fr", "x" * 12, _adresse_ip(203))
        self.assertEqual((inconnu.status_code, connu.status_code), (429, 429))
        self.assertEqual([str(m) for m in inconnu.context["messages"]], [str(m) for m in connu.context["messages"]])

    def test_other_accounts_are_not_affected(self):
        User.objects.create_user("autre@agence.fr", "autre@agence.fr", self.mot_de_passe)
        self._echecs_depuis_des_adresses_differentes("cible@agence.fr")
        self.assertEqual(self._essai("autre@agence.fr", self.mot_de_passe, _adresse_ip(210)).status_code, 302)

    def test_the_window_slides_and_the_lock_is_never_permanent(self):
        with mock.patch("identites.limitation.time.time", return_value=1_000.0):
            self._echecs_depuis_des_adresses_differentes("cible@agence.fr")
            self.assertEqual(self._essai("cible@agence.fr", self.mot_de_passe, _adresse_ip(220)).status_code, 429)
        with mock.patch("identites.limitation.time.time", return_value=1_000.0 + 3601):
            reponse = self._essai("cible@agence.fr", self.mot_de_passe, _adresse_ip(221))
        self.assertEqual(reponse.status_code, 302)

    def test_blocked_attempts_are_not_counted_so_hammering_cannot_extend_the_lock(self):
        with mock.patch("identites.limitation.time.time", return_value=1_000.0):
            self._echecs_depuis_des_adresses_differentes("cible@agence.fr")
        with mock.patch("identites.limitation.time.time", return_value=1_000.0 + 3000):
            for n in range(30):
                self.assertEqual(self._essai("cible@agence.fr", "faux", _adresse_ip(100 + n)).status_code, 429)
        with mock.patch("identites.limitation.time.time", return_value=1_000.0 + 3601):
            self.assertEqual(self._essai("cible@agence.fr", self.mot_de_passe, _adresse_ip(230)).status_code, 302)

    def test_no_clear_identifier_appears_in_a_cache_key(self):
        self._echecs_depuis_des_adresses_differentes("cible@agence.fr", 2)
        cles = " ".join(str(cle) for cle in cache._cache)
        self.assertTrue(cles)
        self.assertNotIn("cible", cles)
        self.assertNotIn("agence.fr", cles)

    def test_no_clear_identifier_is_logged(self):
        with self.assertNoLogs("accounts.login_throttle", level="DEBUG"), self.assertNoLogs("identites.limitation", level="DEBUG"):
            self._echecs_depuis_des_adresses_differentes("cible@agence.fr", 2)

    def test_a_successful_login_clears_the_account_failures(self):
        self._echecs_depuis_des_adresses_differentes("cible@agence.fr", LIMITE - 1)
        self.assertEqual(self._essai("cible@agence.fr", self.mot_de_passe, _adresse_ip(240)).status_code, 302)
        self.client.logout()
        self._echecs_depuis_des_adresses_differentes("cible@agence.fr", LIMITE - 1)
        self.assertEqual(self._essai("cible@agence.fr", self.mot_de_passe, _adresse_ip(241)).status_code, 302)

    def test_the_admin_login_shares_the_account_ceiling(self):
        self._echecs_depuis_des_adresses_differentes("cible@agence.fr")
        reponse = self.client.post("/admin/login/", {"username": "cible@agence.fr", "password": self.mot_de_passe}, REMOTE_ADDR=_adresse_ip(250))
        self.assertEqual(reponse.status_code, 429)


class ParametrageTests(TestCase):
    def test_defaults_are_reasonable(self):
        from django.conf import settings
        self.assertEqual(settings.IDENTITES_LIMITE_COMPTE, 20)
        self.assertEqual(settings.IDENTITES_FENETRE_COMPTE, 3600)

    def test_a_cache_failure_suspends_the_account_ceiling_without_raising(self):
        with mock.patch.object(login_throttle.cache, "get", side_effect=OSError("down")), self.assertLogs("accounts.login_throttle", level="ERROR"):
            self.assertFalse(login_throttle.is_locked(mock.Mock(META={}), "a@b.fr"))

    def test_the_helper_exposes_a_sliding_window_per_hashed_identifier(self):
        cache.clear()
        with override_settings(IDENTITES_LIMITE_COMPTE=2):
            limitation.noter_echec_compte("test", "X@y.fr")
            self.assertFalse(limitation.compte_verrouille("test", "x@y.fr"))
            limitation.noter_echec_compte("test", " x@Y.fr ")
            self.assertTrue(limitation.compte_verrouille("test", "x@y.fr"))
        cache.clear()


@override_settings(IDENTITES_LIMITE_COMPTE=3, IDENTITES_FENETRE_COMPTE=3600)
class RecuperationParCompteTests(TestCase):
    """Le formulaire de récupération (envoi d'e-mail) est plafonné par adresse visée, quelle que soit l'adresse IP, existante ou non."""

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        User.objects.create_user("cible@agence.fr", "cible@agence.fr", secrets.token_urlsafe(12))

    def _demander(self, email, n):
        return self.client.post(reverse("password_reset"), {"email": email}, REMOTE_ADDR=_adresse_ip(n))

    def test_the_same_target_from_many_addresses_is_stopped_whether_it_exists_or_not(self):
        for email in ("cible@agence.fr", "fantome@agence.fr"):
            cache.clear()
            with self.subTest(email):
                for n in range(3):
                    self.assertEqual(self._demander(email, n + 1).status_code, 302)
                self.assertEqual(self._demander(email, 99).status_code, 429)
