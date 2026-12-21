"""Microsoft Entra : l'issuer contient l'identifiant du tenant (`tid`), il varie donc d'un jeton à l'autre.

Il est reconstruit depuis le `tid` signé du jeton, puis comparé à `iss`. Si IDENTITES_MICROSOFT_TENANT désigne un tenant précis, seul ce
tenant est accepté ; avec `common`, `organizations` ou `consumers` tout tenant correspondant est accepté. Microsoft ne certifie pas
l'adresse e-mail (pas de `email_verified`) : elle n'est jamais tenue pour vérifiée.
"""
import re

from identites.fournisseurs.base import Fournisseur

TENANTS_GENERIQUES = ("common", "organizations", "consumers")
TENANT_COMPTES_PERSONNELS = "9188040d-6c67-4c5e-b112-c2c83b0f5c3a"
_GUID = re.compile(r"\A[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\Z")


class Microsoft(Fournisseur):
    code = "microsoft"
    libelle = "Microsoft"
    url_jwks = "https://login.microsoftonline.com/common/discovery/v2.0/keys"
    variables = ("CLIENT_ID", "CLIENT_SECRET")

    def tenant(self) -> str:
        return self.valeur("TENANT") or "common"

    @property
    def url_autorisation(self) -> str:  # type: ignore[override]
        return f"https://login.microsoftonline.com/{self.tenant()}/oauth2/v2.0/authorize"

    @property
    def url_jeton(self) -> str:  # type: ignore[override]
        return f"https://login.microsoftonline.com/{self.tenant()}/oauth2/v2.0/token"

    def issuer_valide(self, issuer, claims):
        tid = str(claims.get("tid", ""))
        if not _GUID.match(tid) or issuer != f"https://login.microsoftonline.com/{tid}/v2.0":
            return False
        tenant = self.tenant()
        if tenant in TENANTS_GENERIQUES:
            personnel = tid.lower() == TENANT_COMPTES_PERSONNELS
            return not (tenant == "organizations" and personnel) and not (tenant == "consumers" and not personnel)
        return tid.lower() == tenant.lower()

    def sujet(self, claims):
        return f"{claims.get('tid', '')}:{claims.get('sub', '')}"

    def email_verifie(self, claims):
        return False

    def prenom_nom(self, claims, donnees_fournisseur):
        prenom, nom = str(claims.get("given_name", ""))[:150], str(claims.get("family_name", ""))[:150]
        if prenom or nom:
            return prenom, nom
        complet = str(claims.get("name", "")).strip()
        premier, _, reste = complet.partition(" ")
        return premier[:150], reste[:150]
