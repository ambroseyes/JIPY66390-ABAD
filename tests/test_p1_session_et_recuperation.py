"""P1 — perte de session (retour à la page demandée), mauvais identifiants, e-mail déjà utilisé, récupération du mot de passe."""
import secrets

from django.contrib.auth.models import User
from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from tests.juridique import cgu_publiee, donnees_acceptation
from tests.test_inscription_parcours import PARTICULIER

MOT_DE_PASSE = "Zx9!" + secrets.token_urlsafe(12)


class RetourApresConnexionTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user("marie@exemple.test", "marie@exemple.test", MOT_DE_PASSE)
        self.page = reverse("comptes_organisation")

    def _connexion(self, suffixe=""):
        self.client.get(reverse("accounts_login") + suffixe)
        return self.client.post(reverse("accounts_login"), {"email": "marie@exemple.test", "password": MOT_DE_PASSE})

    def test_a_protected_page_without_session_redirects_to_login_carrying_the_requested_page(self):
        reponse = self.client.get(self.page)
        self.assertEqual(reponse.status_code, 302)
        self.assertEqual(reponse["Location"], f"{reverse('accounts_login')}?next={self.page}")

    def test_after_login_the_user_lands_on_the_page_they_asked_for(self):
        reponse = self._connexion(f"?next={self.page}")
        self.assertRedirects(reponse, self.page, fetch_redirect_response=False)

    def test_the_requested_page_is_used_once_only(self):
        self._connexion(f"?next={self.page}")
        self.client.post(reverse("accounts_logout"))
        reponse = self._connexion()
        self.assertNotEqual(reponse["Location"], self.page)

    def test_an_external_or_malformed_destination_is_ignored(self):
        for mauvais in ("https://evil.example/piege", "//evil.example", "javascript:alert(1)", "/\\evil.example"):
            with self.subTest(mauvais):
                self.client.logout()
                reponse = self._connexion(f"?next={mauvais}")
                self.assertNotIn("evil", reponse["Location"])
                self.assertNotIn("javascript", reponse["Location"])

    def test_a_failed_login_keeps_the_requested_page_for_the_next_attempt(self):
        self.client.get(reverse("accounts_login") + f"?next={self.page}")
        self.client.post(reverse("accounts_login"), {"email": "marie@exemple.test", "password": "mauvais-Mot2Passe!"})
        reponse = self.client.post(reverse("accounts_login"), {"email": "marie@exemple.test", "password": MOT_DE_PASSE})
        self.assertRedirects(reponse, self.page, fetch_redirect_response=False)

    def test_wrong_credentials_give_a_clear_message_that_does_not_say_which_part_is_wrong(self):
        for email in ("marie@exemple.test", "inconnu@exemple.test"):
            with self.subTest(email):
                reponse = self.client.post(reverse("accounts_login"), {"email": email, "password": "mauvais-Mot2Passe!"}, follow=True)
                self.assertContains(reponse, "Données incorrectes")
                self.assertContains(reponse, "Mot de passe oublié")


class EmailDejaUtiliseTests(TestCase):
    def setUp(self):
        cache.clear()
        self.cgu = cgu_publiee()
        User.objects.create_user("jean@exemple.test", "jean@exemple.test", MOT_DE_PASSE)

    def test_a_known_address_gets_the_same_answer_as_a_new_one_and_the_holder_is_pointed_to_login_and_recovery_by_email(self):
        """D-R-03 : plus aucun refus visible pour doublon (il révélerait l'existence du compte) ; le titulaire est orienté par e-mail."""
        with override_settings(PUBLIC_SIGNUP=True):
            reponse = self.client.post(reverse("accounts_register_particulier"), {**PARTICULIER, "numero_tel1": "+33611111111", "numero_tel2": "+33622222222", **donnees_acceptation(self.cgu)})
        self.assertEqual((reponse.status_code, reponse["Location"]), (302, reverse("accounts_login")))
        self.assertEqual(User.objects.count(), 1)                    # aucun second compte, aucun compte modifié
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual(message.to, ["jean@exemple.test"])
        corps = message.body.lower()
        self.assertIn("connectez-vous", corps)
        self.assertIn("mot de passe oublié", corps)
        self.assertNotIn("http", corps)                              # aucun lien : rien à cliquer, rien à intercepter


class RecuperationTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user("lea@exemple.test", "lea@exemple.test", MOT_DE_PASSE)

    def test_the_recovery_answer_is_identical_for_a_known_and_an_unknown_address(self):
        connu = self.client.post(reverse("password_reset"), {"email": "lea@exemple.test"})
        inconnu = self.client.post(reverse("password_reset"), {"email": "personne@exemple.test"})
        self.assertEqual((connu.status_code, connu["Location"]), (inconnu.status_code, inconnu["Location"]))
        self.assertEqual(len(mail.outbox), 1)                      # seul l'adresse connue reçoit un message

    def test_the_recovery_link_sets_a_new_password_and_the_old_one_stops_working(self):
        self.client.post(reverse("password_reset"), {"email": "lea@exemple.test"})
        lien = next(ligne for ligne in mail.outbox[0].body.splitlines() if "/reinitialiser-mot-de-passe/" in ligne).strip()
        chemin = lien[lien.index("/reinitialiser-mot-de-passe/"):]
        suite = self.client.get(chemin, follow=True)
        nouveau = "Nv7!" + secrets.token_urlsafe(12)
        envoi = self.client.post(suite.request["PATH_INFO"], {"new_password1": nouveau, "new_password2": nouveau})
        self.assertEqual(envoi.status_code, 302)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(nouveau))
        self.assertFalse(self.user.check_password(MOT_DE_PASSE))

    def test_the_recovery_form_is_limited(self):
        reponse = None
        for _ in range(30):
            reponse = self.client.post(reverse("password_reset"), {"email": "personne@exemple.test"})
            if reponse.status_code == 429:
                break
        self.assertEqual(reponse.status_code, 429)
