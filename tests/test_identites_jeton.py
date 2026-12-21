"""Validation de l'id_token : signature, issuer (dont les tenants Microsoft), audience, expiration, nonce, JWKS, anti-rejeu du flux."""
import secrets
import time
from contextlib import ExitStack

from django.core.cache import cache
from django.test import RequestFactory, TestCase
from joserfc.jwk import RSAKey

from identites import flux, jeton
from identites.erreurs import ErreurFederation
from identites.fournisseurs import registre
from tests.support_identites import (
    ID_CLIENT,
    TENANT_ENTREPRISE,
    TENANT_PERSONNEL,
    FaussairePrestataire,
    environnement,
)


class ValidationIdTokenTests(TestCase):
    def setUp(self):
        cache.clear()
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(environnement())
        self.nonce = secrets.token_urlsafe(16)

    def fournisseur(self, code="google", **surcharges):
        faux = FaussairePrestataire(code).installer(self.stack)
        faux.surcharges = surcharges
        return registre.obtenir(code), faux

    def valider(self, code="google", nonce=None, **surcharges):
        fournisseur, faux = self.fournisseur(code, **surcharges)
        return jeton.valider_id_token(fournisseur, faux.signer(faux.claims(self.nonce)), nonce or self.nonce)

    def refuse(self, code="google", **surcharges):
        with self.assertRaises(ErreurFederation) as ctx:
            self.valider(code, **surcharges)
        self.assertEqual(ctx.exception.code, "jeton_invalide")

    def test_jeton_valide_de_chaque_fournisseur(self):
        for code in ("google", "microsoft", "apple"):
            with self.subTest(code=code):
                self.assertEqual(self.valider(code)["nonce"], self.nonce)

    def test_nonce_different_refuse(self):
        fournisseur, faux = self.fournisseur()
        with self.assertRaises(ErreurFederation):
            jeton.valider_id_token(fournisseur, faux.signer(faux.claims("autre-nonce")), self.nonce)

    def test_audience_refusee(self):
        self.refuse(aud="client-d-un-autre")

    def test_issuer_refuse(self):
        self.refuse(iss="https://accounts.evil.example")

    def test_jeton_expire_refuse(self):
        self.refuse(exp=int(time.time()) - 3600, iat=int(time.time()) - 7200)

    def test_jeton_sans_expiration_refuse(self):
        fournisseur, faux = self.fournisseur()
        faux.sans_claims = ("exp",)
        with self.assertRaises(ErreurFederation):
            jeton.valider_id_token(fournisseur, faux.signer(faux.claims(self.nonce)), self.nonce)

    def test_signature_d_une_autre_cle_refusee(self):
        fournisseur, faux = self.fournisseur()
        faux.cle_de_signature = RSAKey.generate_key(2048, parameters={"kid": faux.cle.kid})
        with self.assertRaises(ErreurFederation):
            jeton.valider_id_token(fournisseur, faux.signer(faux.claims(self.nonce)), self.nonce)

    def test_algorithme_none_refuse(self):
        fournisseur, faux = self.fournisseur()
        import base64
        import json
        entete = base64.urlsafe_b64encode(json.dumps({"alg": "none", "kid": faux.cle.kid}).encode()).rstrip(b"=").decode()
        charge = base64.urlsafe_b64encode(json.dumps(faux.claims(self.nonce)).encode()).rstrip(b"=").decode()
        with self.assertRaises(ErreurFederation):
            jeton.valider_id_token(fournisseur, f"{entete}.{charge}.", self.nonce)

    def test_jeton_illisible_refuse(self):
        fournisseur, _ = self.fournisseur()
        with self.assertRaises(ErreurFederation):
            jeton.valider_id_token(fournisseur, "pas-un-jwt", self.nonce)

    def test_jwks_indisponible_donne_une_erreur_lisible(self):
        fournisseur, faux = self.fournisseur()
        faux.jwks_indisponible = True
        with self.assertRaises(ErreurFederation) as ctx:
            jeton.valider_id_token(fournisseur, faux.signer(faux.claims(self.nonce)), self.nonce)
        self.assertEqual(ctx.exception.code, "fournisseur_indisponible")  # jamais de validation sans signature vérifiée

    def test_microsoft_issuer_suit_le_tenant_du_jeton(self):
        self.assertEqual(self.valider("microsoft")["tid"], TENANT_ENTREPRISE)
        self.assertEqual(self.valider("microsoft", tid=TENANT_PERSONNEL, iss=f"https://login.microsoftonline.com/{TENANT_PERSONNEL}/v2.0")["tid"],
                         TENANT_PERSONNEL)

    def test_microsoft_issuer_incoherent_avec_tid_refuse(self):
        self.refuse("microsoft", iss="https://login.microsoftonline.com/99999999-2222-3333-4444-555555555555/v2.0")

    def test_microsoft_tenant_unique_configure_refuse_les_autres(self):
        with environnement(IDENTITES_MICROSOFT_TENANT="99999999-2222-3333-4444-555555555555"):
            self.refuse("microsoft")

    def test_microsoft_email_jamais_tenu_pour_verifie(self):
        from identites.profil import profil_depuis_claims
        fournisseur, faux = self.fournisseur("microsoft")
        profil = profil_depuis_claims(fournisseur, faux.claims(self.nonce), {})
        self.assertFalse(profil.email_verifie)
        self.assertTrue(profil.sujet.startswith(TENANT_ENTREPRISE + ":"))

    def test_apple_email_verified_en_chaine(self):
        from identites.profil import profil_depuis_claims
        fournisseur, faux = self.fournisseur("apple")
        self.assertTrue(profil_depuis_claims(fournisseur, faux.claims(self.nonce, email_verified="true"), {}).email_verifie)
        self.assertFalse(profil_depuis_claims(fournisseur, faux.claims(self.nonce, email_verified="false"), {}).email_verifie)

    def test_audience_multiple_sans_azp_refusee(self):
        self.refuse(aud=[ID_CLIENT, "autre"])


class FournisseurConfigureTests(TestCase):
    def test_non_configure_est_absent(self):
        with environnement(IDENTITES_GOOGLE_CLIENT_SECRET=""):
            self.assertIsNone(registre.obtenir("google"))
            self.assertNotIn("google", [f.code for f in registre.disponibles()])

    def test_apple_exige_ses_quatre_variables(self):
        with environnement(IDENTITES_APPLE_KEY_ID=""):
            self.assertIsNone(registre.obtenir("apple"))

    def test_apple_secret_client_est_un_jwt_es256(self):
        from joserfc import jwt
        from joserfc.jwk import ECKey
        with environnement():
            apple = registre.obtenir("apple")
            secret = apple.secret_client()
            entete = jwt.decode(secret, ECKey.import_key(__import__("os").environ["IDENTITES_APPLE_PRIVATE_KEY"]), algorithms=["ES256"])
            self.assertEqual(entete.claims["aud"], "https://appleid.apple.com")
            self.assertEqual(entete.claims["sub"], ID_CLIENT)

    def test_fournisseur_inconnu(self):
        self.assertIsNone(registre.obtenir("facebook"))


class FluxTests(TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(environnement())
        self.google = registre.obtenir("google")
        self.requete = RequestFactory().get("/")
        from importlib import import_module

        from django.conf import settings
        self.requete.session = import_module(settings.SESSION_ENGINE).SessionStore()

    def demarrer(self):
        url = flux.demarrer(self.requete, self.google, "connexion", "https://app.test/retour")
        return dict(__import__("urllib.parse", fromlist=["parse_qs"]).parse_qs(url.split("?", 1)[1])), url

    def test_url_contient_pkce_state_nonce(self):
        params, url = self.demarrer()
        self.assertTrue(url.startswith(self.google.url_autorisation))
        self.assertEqual(params["code_challenge_method"], ["S256"])
        self.assertEqual(params["response_type"], ["code"])
        for cle in ("state", "nonce", "code_challenge"):
            self.assertGreaterEqual(len(params[cle][0]), 40)

    def test_state_usage_unique(self):
        params, _ = self.demarrer()
        state = params["state"][0]
        flux.consommer(self.requete, state, self.google)
        self.requete.session[flux.CLE_SESSION] = flux.empreinte(state)  # même navigateur rejoue
        with self.assertRaises(ErreurFederation) as ctx:
            flux.consommer(self.requete, state, self.google)
        self.assertEqual(ctx.exception.code, "rejeu")

    def test_state_inconnu_refuse(self):
        with self.assertRaises(ErreurFederation) as ctx:
            flux.consommer(self.requete, "n-importe-quoi", self.google)
        self.assertEqual(ctx.exception.code, "etat_invalide")

    def test_autre_navigateur_refuse(self):
        params, _ = self.demarrer()
        self.requete.session.flush()
        with self.assertRaises(ErreurFederation) as ctx:
            flux.consommer(self.requete, params["state"][0], self.google)
        self.assertEqual(ctx.exception.code, "session_differente")

    def test_flux_expire_refuse(self):
        from datetime import timedelta

        from django.utils import timezone

        from identites.models import FluxAuthentification
        params, _ = self.demarrer()
        FluxAuthentification.objects.update(expire_le=timezone.now() - timedelta(seconds=1))
        with self.assertRaises(ErreurFederation):
            flux.consommer(self.requete, params["state"][0], self.google)

    def test_secrets_effaces_apres_usage(self):
        from identites.models import FluxAuthentification
        params, _ = self.demarrer()
        flux.consommer(self.requete, params["state"][0], self.google)
        ligne = FluxAuthentification.objects.get()
        self.assertEqual((ligne.nonce, ligne.code_verifier, ligne.code_recu), ("", "", ""))
        self.assertNotIn(params["state"][0], ligne.empreinte_state)  # le state n'est stocké que haché

    def test_flux_d_un_autre_fournisseur_refuse(self):
        params, _ = self.demarrer()
        with self.assertRaises(ErreurFederation):
            flux.consommer(self.requete, params["state"][0], registre.obtenir("microsoft"))
