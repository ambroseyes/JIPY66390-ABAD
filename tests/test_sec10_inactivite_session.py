"""SEC-10 : délai d'inactivité de session piloté par l'environnement ; 0 (défaut) = comportement historique inchangé."""
import secrets
from unittest import mock

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from src.reglages_session import delai_inactivite_depuis_env

MAINTENANT = 1_000_000.0


class LectureDeLEnvironnementTests(TestCase):
    def test_default_is_zero_meaning_disabled(self):
        self.assertEqual(delai_inactivite_depuis_env({}), 0)
        self.assertEqual(delai_inactivite_depuis_env({"DJANGO_SESSION_INACTIVITE_SECONDES": "  "}), 0)

    def test_a_positive_integer_is_accepted(self):
        self.assertEqual(delai_inactivite_depuis_env({"DJANGO_SESSION_INACTIVITE_SECONDES": "1800"}), 1800)

    def test_invalid_values_are_refused_at_startup(self):
        for valeur in ("abc", "-5", "1.5"):
            with self.subTest(valeur), self.assertRaises(RuntimeError):
                delai_inactivite_depuis_env({"DJANGO_SESSION_INACTIVITE_SECONDES": valeur})

    def test_the_setting_defaults_to_thirty_minutes_and_zero_stays_available_to_disable(self):
        from django.conf import settings
        self.assertEqual(settings.SESSION_INACTIVITE_SECONDES, 1800)
        self.assertEqual(delai_inactivite_depuis_env({"DJANGO_SESSION_INACTIVITE_SECONDES": "0"}, defaut=1800), 0)
        self.assertIn("src.middleware_inactivite.InactiviteSessionMiddleware", settings.MIDDLEWARE)


class InactiviteTests(TestCase):
    def setUp(self):
        cache.clear()
        self.mot_de_passe = secrets.token_urlsafe(16)
        User.objects.create_user("a@agence.fr", "a@agence.fr", self.mot_de_passe)

    def _connecter(self):
        with mock.patch("src.middleware_inactivite.time.time", return_value=MAINTENANT):
            self.assertTrue(self.client.login(username="a@agence.fr", password=self.mot_de_passe))
            self.client.get(reverse("accounts_mon_compte"))

    def _acces(self, instant):
        with mock.patch("src.middleware_inactivite.time.time", return_value=instant):
            return self.client.get(reverse("accounts_mon_compte"))

    @override_settings(SESSION_INACTIVITE_SECONDES=0, SESSION_DUREE_ABSOLUE_SECONDES=0)
    def test_disabled_keeps_the_session_however_long_the_pause(self):
        self._connecter()
        self.assertEqual(self._acces(MAINTENANT + 10 * 24 * 3600).status_code, 200)
        self.assertIn("_auth_user_id", self.client.session)

    @override_settings(SESSION_INACTIVITE_SECONDES=600)
    def test_activity_within_the_delay_keeps_the_session_and_slides_the_window(self):
        self._connecter()
        self.assertEqual(self._acces(MAINTENANT + 500).status_code, 200)
        self.assertEqual(self._acces(MAINTENANT + 1000).status_code, 200)      # 500 s après la dernière activité, pas 1000
        self.assertIn("_auth_user_id", self.client.session)

    @override_settings(SESSION_INACTIVITE_SECONDES=600)
    def test_a_pause_longer_than_the_delay_ends_the_session(self):
        self._connecter()
        reponse = self._acces(MAINTENANT + 601)
        self.assertEqual(reponse.status_code, 302)
        self.assertNotIn("_auth_user_id", self.client.session)

    @override_settings(SESSION_INACTIVITE_SECONDES=600)
    def test_a_session_without_a_timestamp_is_stamped_not_ended(self):
        self.client.login(username="a@agence.fr", password=self.mot_de_passe)      # connexion sans passer par le middleware
        self.assertEqual(self._acces(MAINTENANT).status_code, 200)
        self.assertIn("_auth_user_id", self.client.session)

    @override_settings(SESSION_INACTIVITE_SECONDES=600)
    def test_anonymous_requests_are_untouched(self):
        self.assertEqual(self.client.get(reverse("accounts_login")).status_code, 200)
        self.assertNotIn("_derniere_activite", self.client.session)
