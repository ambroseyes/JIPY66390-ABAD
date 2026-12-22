"""SEC-09 : à l'inscription (particulier, professionnel, entreprise) un mot de passe trop proche de l'e-mail, du nom ou du prénom est refusé,
sans que la réponse dépende de l'existence de l'adresse (D-R-03)."""
import re

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from tests.juridique import cgu_publiee, donnees_acceptation
from tests.test_inscription_parcours import ENTREPRISE, MOT_DE_PASSE, PARTICULIER, PROFESSIONNEL

PARCOURS = {
    "accounts_register_particulier": PARTICULIER,
    "accounts_register_pro": PROFESSIONNEL,
    "accounts_register_entrep": ENTREPRISE,
}


def _normaliser(html: str) -> str:
    return re.sub(r'name="csrfmiddlewaretoken" value="[^"]+"', "", html)


class SimilariteALInscriptionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.cgu = cgu_publiee()

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

    def _poster(self, nom, donnees, mot_de_passe):
        self.client.logout()
        corps = {**donnees, **donnees_acceptation(self.cgu), "password": mot_de_passe, "password2": mot_de_passe}
        return self.client.post(reverse(nom), corps)

    def test_a_password_equal_to_the_email_is_refused_for_all_three_types(self):
        for nom, donnees in PARCOURS.items():
            with self.subTest(nom):
                reponse = self._poster(nom, donnees, donnees["email"])
                self.assertEqual(reponse.status_code, 200)
                self.assertIn("password2", reponse.context["form"].errors)
                self.assertFalse(User.objects.filter(email=donnees["email"]).exists())

    def test_a_password_close_to_the_name_or_first_name_is_refused_for_the_particulier(self):
        cas = (("nom", {}, "dupont123"), ("prenom", {"prenom": "Jean-Baptiste"}, "jean-baptiste1"))
        for champ, ecart, faible in cas:
            with self.subTest(champ):
                reponse = self._poster("accounts_register_particulier", {**PARTICULIER, **ecart}, faible)
                self.assertEqual(reponse.status_code, 200)
                self.assertIn("password2", reponse.context["form"].errors)

    def test_a_password_close_to_the_company_or_representative_name_is_refused(self):
        cas = (("accounts_register_pro", PROFESSIONNEL, "nom_etabl"), ("accounts_register_entrep", ENTREPRISE, "nom_entreprise"))
        for nom, donnees, champ in cas:
            with self.subTest(nom):
                faible = donnees[champ].replace(" ", "").lower() + "2026"
                reponse = self._poster(nom, donnees, faible)
                self.assertIn("password2", reponse.context["form"].errors)

    def test_a_strong_unrelated_password_is_still_accepted(self):
        for nom, donnees in PARCOURS.items():
            with self.subTest(nom):
                User.objects.filter(email=donnees["email"]).delete()
                self.assertEqual(self._poster(nom, donnees, MOT_DE_PASSE).status_code, 302)

    def test_the_refusal_is_identical_whether_the_address_already_has_an_account(self):
        for nom, donnees in PARCOURS.items():
            with self.subTest(nom):
                faible = donnees["email"]
                User.objects.filter(email=donnees["email"]).delete()
                neuve = self._poster(nom, donnees, faible)
                User.objects.create_user(username=donnees["email"], email=donnees["email"], password=MOT_DE_PASSE)
                connue = self._poster(nom, donnees, faible)
                self.assertEqual(neuve.status_code, connue.status_code)
                self.assertEqual(_normaliser(neuve.content.decode()), _normaliser(connue.content.decode()))
                User.objects.all().delete()
