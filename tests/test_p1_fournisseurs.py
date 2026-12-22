"""P1 — compléments de preuve sur les fournisseurs. Jetons de TEST signés avec une clé générée à l'exécution : cela prouve la logique de validation
de XXL-Lockimmo, PAS la compatibilité avec Google, Microsoft ou Apple réels (aucun identifiant réel n'existe)."""
import base64
import hashlib
import json
from urllib.parse import parse_qs, urlsplit

from django.contrib.auth.models import User
from django.urls import reverse

from identites.models import IdentiteExterne
from tests.juridique import donnees_acceptation
from tests.test_identites_liaison import LiaisonBase
from tests.test_identites_parcours import CODES, ParcoursBase


class PkceTests(ParcoursBase):
    def test_the_verifier_sent_to_the_token_endpoint_matches_the_challenge_sent_to_the_provider(self):
        for code in CODES:
            with self.subTest(code):
                self.client.logout()
                faux = self.prestataire(code)
                depart = self.client.get(reverse("identites_connexion", args=[code]))
                query = {k: v[0] for k, v in parse_qs(urlsplit(depart["Location"]).query).items()}
                requete = faux.preparer(depart["Location"])
                self.client.get(reverse("identites_retour", args=[code]), {"code": "c1", "state": requete["state"]})
                verifier = faux.appels_jeton[-1]["code_verifier"]
                attendu = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
                self.assertEqual(query["code_challenge"], attendu)
                self.assertEqual(query["code_challenge_method"], "S256")
                self.assertGreaterEqual(len(verifier), 43)          # RFC 7636 : 43 à 128 caractères


class AnnulationTests(ParcoursBase):
    def test_apple_cancellation_through_form_post_returns_to_the_login_page_with_a_message(self):
        self.prestataire("apple")
        depart = self.client.get(reverse("identites_connexion", args=["apple"]))
        etat = parse_qs(urlsplit(depart["Location"]).query)["state"][0]
        reponse = self.client.post(reverse("identites_retour", args=["apple"]), {"error": "user_cancelled_authorize", "state": etat})
        self.assertEqual(reponse.status_code, 303)
        suite = self.client.get(reponse["Location"])
        self.assertRedirects(suite, reverse("accounts_login"), fetch_redirect_response=False)
        self.assertContains(self.client.get(reverse("accounts_login")), "annulé")
        self.assertFalse(IdentiteExterne.objects.exists())
        self.assertFalse(User.objects.exists())


class AppleNomUneSeuleFoisTests(ParcoursBase):
    def test_a_later_login_without_the_name_never_erases_the_name_given_the_first_time(self):
        faux = self.prestataire("apple")
        depart = self.client.get(reverse("identites_connexion", args=["apple"]))
        requete = faux.preparer(depart["Location"], sub="a-nom", email="x@privaterelay.appleid.com")
        reponse = self.client.post(reverse("identites_retour", args=["apple"]), {
            "code": "c", "state": requete["state"], "user": json.dumps({"name": {"firstName": "Zoé", "lastName": "Martin"}})})
        self.client.get(reponse["Location"])
        self.client.post(reverse("identites_inscription"), donnees_acceptation(self.cgu))
        self.client.post(reverse("accounts_logout"))
        self.aller_et_revenir("apple", faux, sub="a-nom", email="x@privaterelay.appleid.com")      # Apple n'envoie plus le nom
        user = IdentiteExterne.objects.get().user
        self.assertEqual((user.first_name, user.last_name), ("Zoé", "Martin"))
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)


class AnnulationLiaisonTests(LiaisonBase):
    def test_a_cancelled_link_attempt_returns_to_the_methods_page_and_links_nothing(self):
        self.prestataire("google")
        depart = self.client.post(reverse("identites_lier", args=["google"]))
        etat = parse_qs(urlsplit(depart["Location"]).query)["state"][0]
        retour = self.client.get(reverse("identites_retour", args=["google"]), {"error": "access_denied", "state": etat})
        self.assertRedirects(retour, reverse("identites_methodes"), fetch_redirect_response=False)
        self.assertContains(self.client.get(reverse("identites_methodes")), "annulé")
        self.assertFalse(IdentiteExterne.objects.exists())
