"""Flux d'autorisation OIDC : state, nonce et PKCE générés côté serveur, usage unique, expiration courte, liés au navigateur par la session."""
import base64
import hashlib
import secrets
from dataclasses import dataclass
from datetime import timedelta
from urllib.parse import urlencode

from django.utils import timezone

from identites.erreurs import ErreurFederation
from identites.fournisseurs.base import Fournisseur
from identites.models import FluxAuthentification

DUREE_FLUX = timedelta(minutes=10)
CLE_SESSION = "identites_state"


@dataclass(frozen=True)
class FluxConsomme:
    pk: int
    fournisseur: str
    intention: str
    user_id: int | None
    nonce: str
    code_verifier: str
    code_recu: str
    donnees_fournisseur: dict


def empreinte(state: str) -> str:
    return hashlib.sha256(state.encode()).hexdigest()


def _challenge(verifier: str) -> str:
    return base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()


def demarrer(request, fournisseur: Fournisseur, intention: str, redirect_uri: str, user=None) -> str:
    """Crée le flux, l'attache à la session du navigateur et renvoie l'URL d'autorisation du fournisseur."""
    state, nonce, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(32), secrets.token_urlsafe(64)
    FluxAuthentification.objects.create(
        empreinte_state=empreinte(state), fournisseur=fournisseur.code, intention=intention, user=user,
        nonce=nonce, code_verifier=verifier, expire_le=timezone.now() + DUREE_FLUX)
    request.session[CLE_SESSION] = empreinte(state)
    parametres = {
        "response_type": "code", "client_id": fournisseur.client_id(), "redirect_uri": redirect_uri,
        "scope": " ".join(("openid", *fournisseur.scopes)) if "openid" not in fournisseur.scopes else " ".join(fournisseur.scopes),
        "state": state, "nonce": nonce, "code_challenge": _challenge(verifier), "code_challenge_method": "S256",
        **fournisseur.parametres_autorisation(),
    }
    return f"{fournisseur.url_autorisation}?{urlencode(parametres)}"


def deposer_retour(state: str, code: str, donnees_fournisseur: dict) -> None:
    """Retour en form_post (POST inter-sites, sans cookie de session) : le code attend côté serveur la redirection GET qui le reprendra."""
    FluxAuthentification.objects.filter(empreinte_state=empreinte(state), utilise_le__isnull=True, expire_le__gt=timezone.now()).update(
        code_recu=code[:2048], donnees_fournisseur=donnees_fournisseur)


def consommer(request, state: str, fournisseur: Fournisseur) -> FluxConsomme:
    """Usage unique : vérifie state, navigateur, fournisseur et expiration, puis marque le flux utilisé et efface ses secrets."""
    if not state:
        raise ErreurFederation("etat_invalide")
    flux = FluxAuthentification.objects.filter(empreinte_state=empreinte(state)).first()
    if flux is None or flux.fournisseur != fournisseur.code:
        raise ErreurFederation("etat_invalide")
    if flux.utilise_le is not None:
        raise ErreurFederation("rejeu")
    if flux.expire_le <= timezone.now():
        raise ErreurFederation("etat_invalide")
    if request.session.get(CLE_SESSION) != flux.empreinte_state:
        raise ErreurFederation("session_differente")
    pris = FluxAuthentification.objects.filter(pk=flux.pk, utilise_le__isnull=True).update(
        utilise_le=timezone.now(), nonce="", code_verifier="", code_recu="")
    if pris != 1:                                   # un autre traitement l'a pris entre-temps : c'est un rejeu
        raise ErreurFederation("rejeu")
    request.session.pop(CLE_SESSION, None)
    return FluxConsomme(flux.pk, flux.fournisseur, flux.intention, flux.user_id, flux.nonce, flux.code_verifier, flux.code_recu,
                        flux.donnees_fournisseur)
