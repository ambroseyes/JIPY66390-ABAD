"""SEC-11 (réinitialisation) : jeton à durée courte et à usage unique, lien bâti sur un domaine de confiance, aucune session ancienne qui survive.

Les mots de passe sont générés à l'exécution : aucun secret littéral.
"""
import secrets
from datetime import datetime, timedelta
from unittest import mock

from django.contrib.auth.models import User
from django.contrib.auth.tokens import PasswordResetTokenGenerator
from django.contrib.sessions.backends.db import SessionStore
from django.core import mail
from django.core.cache import cache
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from core import sessions as sessions_utilisateur
from core.models import SessionUtilisateur

ADRESSE = "titulaire@exemple.test"


def _mot_de_passe():
    return "Zq8!" + secrets.token_urlsafe(14)


def _chemin_du_lien(message):
    ligne = next(l for l in message.body.splitlines() if "/reinitialiser-mot-de-passe/" in l).strip()
    return ligne, ligne[ligne.index("/reinitialiser-mot-de-passe/"):]


class Base(TestCase):
    def setUp(self):
        cache.clear()
        self.ancien = _mot_de_passe()
        self.user = User.objects.create_user(ADRESSE, ADRESSE, self.ancien)

    def demander(self, adresse=ADRESSE, **extra):
        return self.client.post(reverse("password_reset"), {"email": adresse}, **extra)

    def lien(self):
        self.demander()
        return _chemin_du_lien(mail.outbox[-1])

    def choisir(self, chemin, nouveau):
        suite = self.client.get(chemin, follow=True)
        return suite, self.client.post(suite.request["PATH_INFO"], {"new_password1": nouveau, "new_password2": nouveau})


class DureeDuJetonTests(Base):
    def test_the_default_validity_is_thirty_minutes(self):
        from django.conf import settings
        self.assertEqual(settings.PASSWORD_RESET_TIMEOUT, 1800)

    def test_a_fresh_link_works(self):
        nouveau = _mot_de_passe()
        _, chemin = self.lien()
        _, reponse = self.choisir(chemin, nouveau)
        self.assertEqual(reponse.status_code, 302)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(nouveau))

    def test_a_link_older_than_the_validity_is_refused(self):
        _, chemin = self.lien()
        futur = datetime.now() + timedelta(seconds=1801)
        with mock.patch.object(PasswordResetTokenGenerator, "_now", return_value=futur):
            suite = self.client.get(chemin, follow=True)
        self.assertFalse(suite.context["validlink"])
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(self.ancien))

    def test_a_link_within_the_validity_is_still_accepted(self):
        _, chemin = self.lien()
        futur = datetime.now() + timedelta(seconds=1500)
        with mock.patch.object(PasswordResetTokenGenerator, "_now", return_value=futur):
            suite = self.client.get(chemin, follow=True)
        self.assertTrue(suite.context["validlink"])

    def test_a_used_link_cannot_be_used_again(self):
        _, chemin = self.lien()
        _, premiere = self.choisir(chemin, _mot_de_passe())
        self.assertEqual(premiere.status_code, 302)
        autre = Client()
        suite = autre.get(chemin, follow=True)
        self.assertFalse(suite.context["validlink"])

    def test_a_modified_token_is_refused(self):
        _, chemin = self.lien()
        morceaux = chemin.rstrip("/").split("/")
        morceaux[-1] = morceaux[-1][:-1] + ("a" if morceaux[-1][-1] != "a" else "b")
        suite = Client().get("/".join(morceaux) + "/", follow=True)
        self.assertFalse(suite.context["validlink"])

    def test_a_token_paired_with_another_account_is_refused(self):
        autre = User.objects.create_user("autre@exemple.test", "autre@exemple.test", _mot_de_passe())
        _, chemin = self.lien()
        morceaux = chemin.rstrip("/").split("/")
        from django.utils.encoding import force_bytes
        from django.utils.http import urlsafe_base64_encode
        morceaux[-2] = urlsafe_base64_encode(force_bytes(autre.pk))
        suite = Client().get("/".join(morceaux) + "/", follow=True)
        self.assertFalse(suite.context["validlink"])

    def test_the_link_of_a_deactivated_account_is_refused(self):
        _, chemin = self.lien()
        User.objects.filter(pk=self.user.pk).update(is_active=False)
        suite = Client().get(chemin, follow=True)
        self.assertFalse(suite.context["validlink"])

    def test_a_deactivated_account_gets_no_link_and_the_same_answer(self):
        User.objects.filter(pk=self.user.pk).update(is_active=False)
        reponse = self.demander()
        self.assertEqual(reponse.status_code, 302)
        self.assertEqual(len(mail.outbox), 0)


class DomaineDeConfianceTests(Base):
    @override_settings(DOMAINE_PUBLIC="app.exemple.test")
    def test_the_link_uses_the_configured_domain_not_the_request_host(self):
        self.demander()
        lien, _ = _chemin_du_lien(mail.outbox[0])
        self.assertTrue(lien.startswith("https://app.exemple.test/reinitialiser-mot-de-passe/"), lien)

    @override_settings(DOMAINE_PUBLIC="")
    def test_without_configuration_the_link_is_https_and_uses_a_validated_host(self):
        self.demander()
        lien, _ = _chemin_du_lien(mail.outbox[0])
        self.assertTrue(lien.startswith("https://testserver/"), lien)

    def test_an_unlisted_host_header_sends_nothing(self):
        reponse = self.demander(HTTP_HOST="evil.example")
        self.assertEqual(reponse.status_code, 400)
        self.assertEqual(len(mail.outbox), 0)

    @override_settings(DOMAINE_PUBLIC="app.exemple.test")
    def test_a_forwarded_host_header_is_ignored(self):
        self.demander(HTTP_X_FORWARDED_HOST="evil.example")
        lien, _ = _chemin_du_lien(mail.outbox[0])
        self.assertNotIn("evil", lien)

    def test_a_wildcard_public_domain_is_refused_at_startup(self):
        from src.reglages_session import domaine_public_depuis_env
        for valeur in ("*", "https://app.exemple.test", "app.exemple.test/x", "a b", ".exemple.test"):
            with self.subTest(valeur), self.assertRaises(RuntimeError):
                domaine_public_depuis_env({"DJANGO_DOMAINE_PUBLIC": valeur})
        self.assertEqual(domaine_public_depuis_env({"DJANGO_DOMAINE_PUBLIC": "app.exemple.test"}), "app.exemple.test")
        self.assertEqual(domaine_public_depuis_env({}), "")


class RevocationApresReinitialisationTests(Base):
    def _session_ouverte(self):
        autre = Client()
        self.assertTrue(autre.login(username=ADRESSE, password=self.ancien))
        self.assertEqual(autre.get(reverse("accounts_mon_compte")).status_code, 200)
        return autre

    def test_an_older_session_is_closed_after_a_reset(self):
        ancienne = self._session_ouverte()
        _, chemin = self.lien()
        self.choisir(chemin, _mot_de_passe())
        reponse = ancienne.get(reverse("accounts_mon_compte"))
        self.assertEqual(reponse.status_code, 302)
        self.assertIn(reverse("accounts_login"), reponse["Location"])

    def test_every_session_of_the_account_is_deleted_from_the_store_after_a_reset(self):
        ancienne = self._session_ouverte()
        cle = ancienne.cookies["sessionid"].value
        self.assertTrue(SessionStore(session_key=cle).exists(cle))
        _, chemin = self.lien()
        self.choisir(chemin, _mot_de_passe())
        self.assertFalse(SessionStore(session_key=cle).exists(cle))
        self.assertEqual(SessionUtilisateur.objects.filter(user=self.user).count(), 0)

    def test_the_reset_does_not_open_a_session(self):
        _, chemin = self.lien()
        suite, _ = self.choisir(chemin, _mot_de_passe())
        self.assertEqual(self.client.get(reverse("accounts_mon_compte")).status_code, 302)
        self.assertNotIn("_auth_user_id", self.client.session)
        del suite

    def test_the_reset_of_one_account_leaves_the_sessions_of_another_alone(self):
        autre = User.objects.create_user("autre@exemple.test", "autre@exemple.test", self.ancien)
        client_autre = Client()
        self.assertTrue(client_autre.login(username=autre.username, password=self.ancien))
        _, chemin = self.lien()
        self.choisir(chemin, _mot_de_passe())
        self.assertEqual(client_autre.get(reverse("accounts_mon_compte")).status_code, 200)
        self.assertGreaterEqual(len(sessions_utilisateur.lister(autre)), 1)


class LimitesEtEntreesVidesTests(Base):
    def _etat_a(self, secondes):
        _, chemin = self.lien()
        futur = datetime.now() + timedelta(seconds=secondes)
        with mock.patch.object(PasswordResetTokenGenerator, "_now", return_value=futur):
            return self.client.get(chemin, follow=True).context["validlink"]

    def test_the_exact_limit_is_still_accepted_and_one_second_more_is_refused(self):
        self.assertTrue(self._etat_a(1800 - 1))
        self.client = Client()
        self.assertFalse(self._etat_a(1800 + 2))

    def test_an_empty_or_missing_address_sends_nothing(self):
        for valeur in ("", "   "):
            with self.subTest(valeur):
                self.demander(valeur)
        self.assertEqual(len(mail.outbox), 0)

    def test_an_empty_or_malformed_token_is_refused(self):
        from django.utils.encoding import force_bytes
        from django.utils.http import urlsafe_base64_encode
        uid = urlsafe_base64_encode(force_bytes(self.user.pk))
        for jeton in ("x", "abc-def", "-", "zzzzzz-"):
            with self.subTest(jeton):
                suite = Client().get(f"/reinitialiser-mot-de-passe/{uid}/{jeton}/", follow=True)
                self.assertFalse(suite.context["validlink"])
