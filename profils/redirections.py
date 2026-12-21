from django.http import HttpRequest
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme


def adresse_sure(request: HttpRequest, valeur: str | None, defaut: str | None = None) -> str:
    """`valeur` si elle désigne une page de CE site (même hôte, schéma admis), sinon `defaut` (la page du compte). Jamais de redirection ouverte."""
    if valeur and valeur.startswith("/") and url_has_allowed_host_and_scheme(
            valeur, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        return valeur
    return defaut or reverse("accounts_mon_compte")
