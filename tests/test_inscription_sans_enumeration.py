"""D-R-03 : l'inscription par e-mail ne révèle jamais si une adresse a déjà un compte (même code, même message, même page),
et le titulaire d'un compte existant est prévenu par un e-mail d'information (sans lien de connexion, sans fusion)."""
import re

from django.contrib.auth.models import User
from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from tests.juridique import cgu_publiee, donnees_acceptation
from tests.test_inscription_parcours import MOT_DE_PASSE, PARCOURS


def _normaliser(html: str) -> str:
    """Retire ce qui varie légitimement d'une réponse à l'autre (jeton CSRF)."""
    return re.sub(r'name="csrfmiddlewaretoken" value="[^"]+"', "", html)


class InscriptionSansEnumerationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.cgu = cgu_publiee()

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)       # le plafond d'inscription est partagé : ne rien laisser aux classes suivantes

    def _poster(self, nom, donnees, **ecarts):
        self.client.logout()
        return self.client.post(reverse(nom), {**donnees, **donnees_acceptation(self.cgu), **ecarts}, follow=True)

    def test_existing_and_new_address_get_the_same_status_page_and_messages(self):
        for nom, donnees in PARCOURS.items():
            with self.subTest(type=nom):
                User.objects.filter(email=donnees["email"]).delete()
                neuve = self._poster(nom, donnees)
                User.objects.all().delete()          # le compte (et son profil) créé par la première inscription disparaît
                User.objects.create_user(username=donnees["email"], email=donnees["email"], password=MOT_DE_PASSE)
                cache.clear()
                existante = self._poster(nom, donnees)
                self.assertEqual(User.objects.filter(email=donnees["email"]).count(), 1)
                self.assertEqual(neuve.redirect_chain, existante.redirect_chain)
                self.assertEqual(neuve.status_code, existante.status_code)
                self.assertEqual([str(m) for m in neuve.context["messages"]], [str(m) for m in existante.context["messages"]])
                self.assertEqual(_normaliser(neuve.content.decode()), _normaliser(existante.content.decode()))

    def test_an_existing_address_never_shows_an_availability_message_nor_an_error_on_the_email(self):
        for nom, donnees in PARCOURS.items():
            with self.subTest(type=nom):
                User.objects.create_user(username=donnees["email"], email=donnees["email"], password=MOT_DE_PASSE)
                texte = self._poster(nom, donnees).content.decode()
                for indice in ("déjà utilisée", "ne peut pas servir", "indisponible"):
                    self.assertNotIn(indice, texte)

    def test_other_field_errors_do_not_depend_on_the_address_existing(self):
        for nom, donnees in PARCOURS.items():
            with self.subTest(type=nom):
                User.objects.filter(email=donnees["email"]).delete()
                neuve = self.client.post(reverse(nom), {**donnees, **donnees_acceptation(self.cgu), "password2": "autre"})
                User.objects.create_user(username=donnees["email"], email=donnees["email"], password=MOT_DE_PASSE)
                existante = self.client.post(reverse(nom), {**donnees, **donnees_acceptation(self.cgu), "password2": "autre"})
                self.assertEqual(neuve.status_code, existante.status_code)
                self.assertEqual(_normaliser(neuve.content.decode()), _normaliser(existante.content.decode()))
                User.objects.all().delete()

    def test_the_holder_gets_one_information_email_without_login_link_and_nothing_is_merged_or_created(self):
        for nom, donnees in PARCOURS.items():
            with self.subTest(type=nom):
                mail.outbox.clear()
                User.objects.all().delete()
                titulaire = User.objects.create_user(username=donnees["email"], email=donnees["email"], password=MOT_DE_PASSE)
                self._poster(nom, donnees, password="Nouveau!" + MOT_DE_PASSE, password2="Nouveau!" + MOT_DE_PASSE)
                self.assertEqual(User.objects.count(), 1)
                titulaire.refresh_from_db()
                self.assertTrue(titulaire.check_password(MOT_DE_PASSE), "le mot de passe du titulaire n'est pas remplacé")
                self.assertEqual(len(mail.outbox), 1)
                self.assertEqual(mail.outbox[0].to, [donnees["email"]])
                corps = mail.outbox[0].body + "".join(a[0] for a in mail.outbox[0].alternatives)
                self.assertNotRegex(corps, r"https?://")
                self.assertNotIn("/XXL-IMMO", corps)
                self.assertNotIn("password", corps.lower().replace("mot de passe", ""))

    def test_a_failing_information_email_changes_nothing_visible(self):
        from unittest import mock
        donnees = PARCOURS["accounts_register_particulier"]
        User.objects.create_user(username=donnees["email"], email=donnees["email"], password=MOT_DE_PASSE)
        with mock.patch("accounts.views.envoyer_information_adresse_connue", side_effect=OSError("panne")):
            reponse = self._poster("accounts_register_particulier", donnees)
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(User.objects.count(), 1)
