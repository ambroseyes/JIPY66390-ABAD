"""Audit identité : l'e-mail identifie un compte sans tenir compte de la casse (pas de doublon « Bob@x » / « bob@x »)."""
import secrets

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse

from tests.juridique import cgu_publiee, donnees_acceptation

MOT_DE_PASSE = "Zx9!" + secrets.token_urlsafe(12)
PARTICULIER = {"nom": "Dupont", "prenom": "Jean", "password": MOT_DE_PASSE, "password2": MOT_DE_PASSE, "adresse": "1 rue de l'Exemple",
               "code_postal": "75000", "cplt_adresse": "", "numero_tel1": "+33612345678", "numero_tel2": "+33698765432", "actived": "on"}


@override_settings(PUBLIC_SIGNUP=True)
class EmailInsensibleALaCasseTests(TestCase):
    def setUp(self):
        self.cgu = cgu_publiee()
        User.objects.create_user("bob@exemple.test", "bob@exemple.test", MOT_DE_PASSE)

    def _inscrire(self, email, **tel):
        donnees = {**PARTICULIER, "email": email, **tel, **donnees_acceptation(self.cgu)}
        return self.client.post(reverse("accounts_register_particulier"), donnees)

    def test_a_case_variant_of_an_existing_email_creates_no_second_account_and_answers_like_a_new_one(self):
        reponse = self._inscrire("Bob@Exemple.test", numero_tel1="+33611111111", numero_tel2="+33622222222")
        self.assertEqual(reponse.status_code, 302)       # même réponse qu'une adresse neuve (D-R-03), mais aucun second compte
        self.assertEqual(User.objects.filter(email__iexact="bob@exemple.test").count(), 1)
