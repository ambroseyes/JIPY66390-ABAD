"""Fournisseur FACTICE pour les tests de fédération d'identité : paire RSA générée à l'exécution, vrais JWT signés, endpoints jeton/JWKS simulés.

Ce n'est PAS un test contre Google, Microsoft ou Apple : seule la logique de validation de XXL-Lockimmo est exercée, avec des jetons réellement signés.
"""
import os
import secrets
import time
from contextlib import ExitStack
from unittest import mock
from urllib.parse import parse_qs, urlsplit

from joserfc import jwt
from joserfc.jwk import ECKey, RSAKey

from identites.erreurs import ErreurFederation

ID_CLIENT = "client-" + secrets.token_hex(4)
TENANT_PERSONNEL = "9188040d-6c67-4c5e-b112-c2c83b0f5c3a"
TENANT_ENTREPRISE = "11111111-2222-3333-4444-555555555555"
ISSUERS = {
    "google": "https://accounts.google.com",
    "microsoft": f"https://login.microsoftonline.com/{TENANT_ENTREPRISE}/v2.0",
    "apple": "https://appleid.apple.com",
}


def environnement(**en_plus):
    """Variables d'environnement qui configurent les trois fournisseurs (valeurs aléatoires, aucun secret littéral)."""
    cle_apple = ECKey.generate_key("P-256").as_pem(private=True).decode()
    valeurs = {
        "IDENTITES_GOOGLE_CLIENT_ID": ID_CLIENT, "IDENTITES_GOOGLE_CLIENT_SECRET": secrets.token_urlsafe(16),
        "IDENTITES_MICROSOFT_CLIENT_ID": ID_CLIENT, "IDENTITES_MICROSOFT_CLIENT_SECRET": secrets.token_urlsafe(16),
        "IDENTITES_APPLE_CLIENT_ID": ID_CLIENT, "IDENTITES_APPLE_TEAM_ID": "TEAM" + secrets.token_hex(3),
        "IDENTITES_APPLE_KEY_ID": "KEY" + secrets.token_hex(3), "IDENTITES_APPLE_PRIVATE_KEY": cle_apple,
    }
    valeurs.update(en_plus)
    return mock.patch.dict(os.environ, valeurs)


class FaussairePrestataire:
    """Un fournisseur simulé : signe les id_token, sert le JWKS et répond à l'échange du code (les appels HTTP sont interceptés)."""

    def __init__(self, code="google"):
        self.code = code
        self.cle = RSAKey.generate_key(2048, parameters={"kid": "kid-" + secrets.token_hex(3), "use": "sig", "alg": "RS256"})
        self.jwks_indisponible = False
        self.jeton_indisponible = False
        self.appels_jeton: list[dict] = []
        self.id_token_suivant: str | None = None
        self.surcharges: dict = {}
        self.sans_claims: tuple[str, ...] = ()
        self.cle_de_signature = self.cle

    def claims(self, nonce, sub="sujet-" + secrets.token_hex(4), **surcharges):
        maintenant = int(time.time())
        base = {"iss": ISSUERS[self.code], "aud": ID_CLIENT, "sub": sub, "iat": maintenant, "exp": maintenant + 300, "nonce": nonce,
                "email": f"{sub}@exemple.test", "email_verified": True, "given_name": "Camille", "family_name": "Durand"}
        if self.code == "microsoft":
            base.update(tid=TENANT_ENTREPRISE)
            base.pop("email_verified")
        base.update(self.surcharges)
        base.update(surcharges)
        for nom in self.sans_claims:
            base.pop(nom, None)
        return base

    def signer(self, claims, cle=None, alg="RS256"):
        cle = cle or self.cle_de_signature
        return jwt.encode({"alg": alg, "kid": self.cle.kid}, claims, cle)

    def jwks(self):
        return self.cle.as_dict(private=False) and {"keys": [self.cle.as_dict(private=False)]}

    def _post(self, url, donnees):
        self.appels_jeton.append(dict(donnees))
        if self.jeton_indisponible:
            raise ErreurFederation("fournisseur_indisponible")
        return {"id_token": self.id_token_suivant, "access_token": "x", "token_type": "Bearer"}

    def _get(self, url):
        if self.jwks_indisponible:
            raise ErreurFederation("fournisseur_indisponible")
        return self.jwks()

    def installer(self, stack: ExitStack):
        stack.enter_context(mock.patch("identites.http.post_formulaire", side_effect=self._post))
        stack.enter_context(mock.patch("identites.http.get_json", side_effect=self._get))
        return self

    def preparer(self, url_autorisation: str, **surcharges):
        """Simule l'utilisateur qui s'authentifie : lit nonce/state dans l'URL d'autorisation et prépare l'id_token signé qu'on renverra."""
        requete = {k: v[0] for k, v in parse_qs(urlsplit(url_autorisation).query).items()}
        nonce = surcharges.pop("nonce", requete["nonce"])
        self.id_token_suivant = self.signer(self.claims(nonce, **surcharges))
        return requete
