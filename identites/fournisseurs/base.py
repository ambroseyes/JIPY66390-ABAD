"""Un fournisseur OpenID Connect = une classe : points d'accès, configuration (environnement), règles d'issuer et d'e-mail.

Ajouter un fournisseur : sous-classer `Fournisseur`, renseigner ses points d'accès et `variables`, l'inscrire avec `registre.enregistrer`.
Un fournisseur dont une variable manque n'est pas configuré : il est masqué et sa route répond 404, il n'est jamais simulé.
"""
import os
from collections.abc import Mapping
from typing import Any


def vrai(valeur: Any) -> bool:
    """Apple envoie `email_verified` en chaîne (« true »), les autres en booléen."""
    return valeur is True or (isinstance(valeur, str) and valeur.strip().lower() == "true")


class Fournisseur:
    code: str = ""
    libelle: str = ""
    url_autorisation: str = ""
    url_jeton: str = ""
    url_jwks: str = ""
    scopes: tuple[str, ...] = ("openid", "email", "profile")
    response_mode: str = ""           # « form_post » pour Apple ; vide = redirection GET
    algorithmes: tuple[str, ...] = ("RS256",)
    variables: tuple[str, ...] = ()   # variables d'environnement obligatoires (suffixes de IDENTITES_<CODE>_)

    def valeur(self, nom: str, environ: Mapping[str, str] | None = None) -> str:
        environ = os.environ if environ is None else environ
        return environ.get(f"IDENTITES_{self.code.upper()}_{nom}", "").strip()

    def est_configure(self) -> bool:
        return all(self.valeur(nom) for nom in self.variables)

    def client_id(self) -> str:
        return self.valeur("CLIENT_ID")

    def secret_client(self) -> str:
        return self.valeur("CLIENT_SECRET")

    def issuer_valide(self, issuer: str, claims: Mapping[str, Any]) -> bool:
        raise NotImplementedError

    def sujet(self, claims: Mapping[str, Any]) -> str:
        """Identifiant immuable : `sub`, jamais l'e-mail."""
        return str(claims.get("sub", ""))

    def email_verifie(self, claims: Mapping[str, Any]) -> bool:
        return vrai(claims.get("email_verified"))

    def prenom_nom(self, claims: Mapping[str, Any], donnees_fournisseur: Mapping[str, Any]) -> tuple[str, str]:
        return str(claims.get("given_name", ""))[:150], str(claims.get("family_name", ""))[:150]

    def parametres_autorisation(self) -> dict[str, str]:
        return {"response_mode": self.response_mode} if self.response_mode else {}
