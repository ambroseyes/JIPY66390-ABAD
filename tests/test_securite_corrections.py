"""Corrections de relecture : code non ASCII, paramètres sensibles, plafond en base, inactivité unifiée, validité du second facteur."""
import secrets
import time
from datetime import timedelta
from unittest import mock

from django.contrib.auth.models import User
from django.core.cache import cache
from django.db import DatabaseError
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from securite import chiffrement, limitation, mfa, totp
from securite.models import AppareilTotp
from src.middleware_inactivite import CLE_ACTIVITE


def _superuser(nom="root"):
    return User.objects.create_user(nom, f"{nom}@agence.fr", secrets.token_urlsafe(16), is_staff=True, is_superuser=True)


def _enroler(user):
    secret = mfa.demarrer_enrolement(user)
    mfa.confirmer_enrolement(user, totp.code_au_pas(secret, totp.pas_courant()))
    return secret


class CodeNonAsciiTests(TestCase):
    def setUp(self):
        self.admin = _superuser()
        _enroler(self.admin)
        self.client.force_login(self.admin)

    def test_a_non_ascii_digit_code_is_a_counted_failure_not_a_500(self):
        self.client.raise_request_exception = False
        for _ in range(limitation.MAX_ECHECS):
            reponse = self.client.post(reverse("securite:mfa_verifier"), {"code": "٣٤٥٦٧٨"})
            self.assertEqual(reponse.status_code, 400)
        self.assertTrue(limitation.est_verrouille(mfa.NOM_LIMITE, self.admin.pk))

    def test_the_verifier_accepts_ascii_digits_only(self):
        self.assertIsNone(totp.verifier("GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ", "٣٤٥٦٧٨"))


class ParametresSensiblesTests(TestCase):
    def test_every_second_factor_view_hides_code_and_password_from_error_reports(self):
        admin = _superuser()
        self.client.force_login(admin)
        for nom in ("mfa_enroler", "mfa_verifier", "reauthentifier", "codes_secours"):
            with self.subTest(vue=nom):
                reponse = self.client.post(reverse(f"securite:{nom}"), {"code": "x", "mot_de_passe": "y"})
                self.assertEqual(reponse.wsgi_request.sensitive_post_parameters, ("code", "mot_de_passe"))


class PlafondEnBaseTests(TestCase):
    def setUp(self):
        self.admin = _superuser()
        _enroler(self.admin)

    def test_simultaneous_attempts_never_exceed_the_ceiling(self):
        """Dix-huit réservations d'affilée (sans que l'une ait fini avant l'autre de compter) : au plus MAX_ECHECS passent.
        La réservation est un UPDATE conditionnel atomique ; l'exécution multi-fils n'est pas possible ici (la table d'audit
        en ajout seul interdit le vidage d'une TransactionTestCase)."""
        resultats = [limitation.reserver(mfa.NOM_LIMITE, self.admin.pk) for _ in range(limitation.MAX_ECHECS * 3 + 3)]
        self.assertEqual(sum(resultats), limitation.MAX_ECHECS)

    def test_the_ceiling_survives_a_cache_restart(self):
        for _ in range(limitation.MAX_ECHECS):
            mfa.verifier(self.admin, "000000")
        cache.clear()
        self.assertFalse(mfa.verifier(self.admin, "000000"))
        self.assertTrue(limitation.est_verrouille(mfa.NOM_LIMITE, self.admin.pk))

    def test_it_fails_closed_when_the_database_counter_fails(self):
        with mock.patch("securite.limitation.CompteurEchecs.objects") as gestionnaire:
            gestionnaire.get_or_create.side_effect = DatabaseError("hors service")
            self.assertFalse(limitation.reserver(mfa.NOM_LIMITE, self.admin.pk))
            self.assertTrue(limitation.est_verrouille(mfa.NOM_LIMITE, self.admin.pk))

    def test_a_success_resets_the_counter_and_the_window_expires(self):
        secret = chiffrement.dechiffrer(AppareilTotp.objects.get(user=self.admin).secret_chiffre)
        for _ in range(3):
            mfa.verifier(self.admin, "000000")
        pas = totp.pas_courant() + 1
        with mock.patch("securite.totp.time.time", return_value=pas * 30):
            self.assertTrue(mfa.verifier(self.admin, totp.code_au_pas(secret, pas)))
        self.assertFalse(limitation.est_verrouille(mfa.NOM_LIMITE, self.admin.pk))
        for _ in range(limitation.MAX_ECHECS):
            limitation.reserver(mfa.NOM_LIMITE, self.admin.pk)
        with mock.patch("securite.limitation.timezone.now", return_value=timezone.now() + timedelta(seconds=limitation.VERROU_SECONDES + 1)):
            self.assertFalse(limitation.est_verrouille(mfa.NOM_LIMITE, self.admin.pk))


class InactiviteUnifieeTests(TestCase):
    def setUp(self):
        self.admin = _superuser()
        self.client.force_login(self.admin)

    def _session(self, **valeurs):
        session = self.client.session
        session.update(valeurs)
        session.save()

    def test_setting_is_the_single_source(self):
        from django.conf import settings
        self.assertEqual(settings.SESSION_INACTIVITE_ADMIN_SECONDES, 900)
        self.assertEqual(settings.SECURITE_ADMIN_INACTIVITE_SECONDES, settings.SESSION_INACTIVITE_ADMIN_SECONDES)

    def test_activity_on_the_application_keeps_the_admin_session_alive(self):
        self.client.get(reverse("admin:index"))
        self._session(securite_admin_derniere_activite=time.time() - 20 * 60)       # dernier passage par l'administration : il y a 20 minutes
        self._session(**{CLE_ACTIVITE: time.time() - 5 * 60})                       # mais actif sur l'application il y a 5 minutes
        self.assertEqual(self.client.get(reverse("admin:index")).status_code, 200)

    def test_real_inactivity_beyond_the_threshold_closes_the_session(self):
        self._session(**{CLE_ACTIVITE: time.time() - 16 * 60})
        self.assertEqual(self.client.get(reverse("admin:index")).status_code, 302)

    def test_a_privileged_visit_on_the_site_refreshes_the_shared_timestamp(self):
        self.client.get("/")
        self.assertIn(CLE_ACTIVITE, self.client.session)


class ValiditeMfaTests(TestCase):
    @override_settings(SECURITE_MFA_ADMIN_OBLIGATOIRE=True, SECURITE_MFA_VALIDITE_SECONDES=3600)
    def test_the_verification_expires_after_its_validity(self):
        admin = _superuser()
        self.client.force_login(admin)
        session = self.client.session
        session[mfa.CLE_SESSION] = {"uid": admin.pk, "a": int(time.time())}
        session.save()
        self.assertEqual(self.client.get(reverse("admin:index")).status_code, 200)
        session = self.client.session
        session[mfa.CLE_SESSION] = {"uid": admin.pk, "a": int(time.time()) - 3601}
        session.save()
        self.assertEqual(self.client.get(reverse("admin:index")).status_code, 302)
