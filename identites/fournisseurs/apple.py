"""Sign in with Apple : le `client_secret` est un JWT ES256 fabriqué à la volée avec la clé privée du compte développeur.

Nom et e-mail ne sont fournis qu'à la PREMIÈRE autorisation (paramètre `user`, JSON, du retour en form_post) ; l'e-mail du jeton peut être
une adresse relais (privaterelay.appleid.com). Le sujet `sub` reste la seule clé d'identité.
"""
import json
import time
from collections.abc import Mapping

from joserfc import jwt as jose_jwt
from joserfc.jwk import ECKey

from identites.fournisseurs.base import Fournisseur, vrai

DUREE_SECRET_SECONDES = 300


class Apple(Fournisseur):
    code = "apple"
    libelle = "Apple"
    url_autorisation = "https://appleid.apple.com/auth/authorize"
    url_jeton = "https://appleid.apple.com/auth/token"
    url_jwks = "https://appleid.apple.com/auth/keys"
    scopes = ("name", "email")        # `openid` est implicite chez Apple
    response_mode = "form_post"       # obligatoire dès que name ou email sont demandés
    variables = ("CLIENT_ID", "TEAM_ID", "KEY_ID", "PRIVATE_KEY")

    def issuer_valide(self, issuer, claims):
        return issuer == "https://appleid.apple.com"

    def secret_client(self) -> str:
        cle = self.valeur("PRIVATE_KEY").replace("\\n", "\n")
        maintenant = int(time.time())
        entete = {"alg": "ES256", "kid": self.valeur("KEY_ID")}
        charge = {"iss": self.valeur("TEAM_ID"), "iat": maintenant, "exp": maintenant + DUREE_SECRET_SECONDES,
                  "aud": "https://appleid.apple.com", "sub": self.client_id()}
        return jose_jwt.encode(entete, charge, ECKey.import_key(cle))

    def email_verifie(self, claims):
        return vrai(claims.get("email_verified"))

    def prenom_nom(self, claims, donnees_fournisseur: Mapping):
        nom = donnees_fournisseur.get("name") if isinstance(donnees_fournisseur, Mapping) else None
        if isinstance(nom, Mapping):
            return str(nom.get("firstName", ""))[:150], str(nom.get("lastName", ""))[:150]
        return "", ""


def lire_utilisateur_apple(brut: str) -> dict:
    """Le paramètre `user` est du JSON fourni par le navigateur : lu défensivement, ignoré s'il est illisible."""
    try:
        valeur = json.loads(brut) if brut else {}
    except ValueError:
        return {}
    return valeur if isinstance(valeur, dict) else {}
