"""Retour à la page demandée après une connexion : le paramètre `next` est gardé en session (le formulaire de connexion ne le porte pas),
validé (même site uniquement) et utilisé UNE fois. Une destination étrangère ou mal formée est ignorée."""
from django.utils.http import url_has_allowed_host_and_scheme

CLE_SESSION = "retour_apres_connexion"


def _sure(request, valeur) -> str:
    if not valeur or not isinstance(valeur, str) or "\\" in valeur or not valeur.startswith("/") or valeur.startswith("//"):
        return ""
    ok = url_has_allowed_host_and_scheme(valeur, allowed_hosts={request.get_host()}, require_https=request.is_secure())
    return valeur if ok else ""


def memoriser(request) -> None:
    """À l'affichage de la page de connexion : retient `next` s'il est sûr, sinon efface l'ancien."""
    destination = _sure(request, request.GET.get("next"))
    if destination:
        request.session[CLE_SESSION] = destination
    else:
        request.session.pop(CLE_SESSION, None)


def destination(request, defaut: str) -> str:
    """La page demandée avant la connexion (une seule fois), sinon `defaut`."""
    return _sure(request, request.session.pop(CLE_SESSION, "")) or defaut
