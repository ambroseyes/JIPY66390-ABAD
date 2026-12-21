from identites.fournisseurs.base import Fournisseur


class Google(Fournisseur):
    code = "google"
    libelle = "Google"
    url_autorisation = "https://accounts.google.com/o/oauth2/v2/auth"
    url_jeton = "https://oauth2.googleapis.com/token"
    url_jwks = "https://www.googleapis.com/oauth2/v3/certs"
    variables = ("CLIENT_ID", "CLIENT_SECRET")

    def issuer_valide(self, issuer, claims):
        return issuer in ("https://accounts.google.com", "accounts.google.com")
