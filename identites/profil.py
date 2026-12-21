"""Échange du code contre un id_token et extraction du profil minimal (sujet, e-mail, nom) : rien d'autre n'est lu, aucun jeton n'est conservé."""
from collections.abc import Mapping
from dataclasses import dataclass

from identites import http
from identites.erreurs import ErreurFederation
from identites.flux import FluxConsomme
from identites.fournisseurs.base import Fournisseur
from identites.jeton import valider_id_token


@dataclass(frozen=True)
class Profil:
    fournisseur: str
    sujet: str
    email: str
    email_verifie: bool
    prenom: str
    nom: str

    def en_dict(self) -> dict:
        return {"fournisseur": self.fournisseur, "sujet": self.sujet, "email": self.email, "email_verifie": self.email_verifie,
                "prenom": self.prenom, "nom": self.nom}


def profil_depuis_retour(fournisseur: Fournisseur, flux: FluxConsomme, code: str, redirect_uri: str) -> Profil:
    if not code:
        raise ErreurFederation("reponse_incomplete")
    reponse = http.post_formulaire(fournisseur.url_jeton, {
        "grant_type": "authorization_code", "code": code, "redirect_uri": redirect_uri, "client_id": fournisseur.client_id(),
        "client_secret": fournisseur.secret_client(), "code_verifier": flux.code_verifier})
    claims = valider_id_token(fournisseur, reponse.get("id_token", ""), flux.nonce)
    return profil_depuis_claims(fournisseur, claims, flux.donnees_fournisseur)


def profil_depuis_claims(fournisseur: Fournisseur, claims: Mapping, donnees_fournisseur: Mapping) -> Profil:
    email = str(claims.get("email", "")).strip().lower()
    prenom, nom = fournisseur.prenom_nom(claims, donnees_fournisseur)
    return Profil(fournisseur.code, fournisseur.sujet(claims), email[:254], bool(email) and fournisseur.email_verifie(claims), prenom, nom)
