"""SEC-01 : une identité fédérée dont l'e-mail n'est pas certifié par le fournisseur ne doit pas révéler qu'un compte porte cette adresse."""
import secrets

from django.contrib.auth.models import User
from django.urls import reverse

from tests.test_identites_parcours import ParcoursBase


class AdresseNonCertifieeTests(ParcoursBase):
    def _reponse(self, adresse_existante: bool):
        if adresse_existante:
            User.objects.create_user("titulaire", "m7@exemple.test", secrets.token_urlsafe(16))
        retour = self.aller_et_revenir("microsoft", self.prestataire("microsoft"), sub="m7")
        return retour["Location"], self.client.get(reverse("accounts_login")).content.decode()

    def test_an_unverified_address_gets_the_same_answer_whether_or_not_an_account_exists(self):
        sans_compte = self._reponse(False)[0]
        self.client.cookies.clear()
        avec_compte = self._reponse(True)[0]
        self.assertEqual(sans_compte, avec_compte)

    def test_an_unverified_address_never_produces_the_existing_account_message(self):
        _, page = self._reponse(True)
        self.assertNotIn("existe déjà", page)

    def test_an_unverified_address_never_links_or_logs_into_the_existing_account(self):
        self._reponse(True)
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertEqual(User.objects.count(), 1)
