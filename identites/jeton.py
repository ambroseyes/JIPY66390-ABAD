"""Validation d'un id_token OIDC : signature (JWKS du fournisseur), issuer, audience, expiration, nonce. Tout écart est un refus."""
import hmac
import time
from collections.abc import Mapping
from typing import Any

from django.core.cache import cache
from joserfc import jwt
from joserfc.errors import JoseError
from joserfc.jwk import KeySet

from identites import http
from identites.erreurs import ErreurFederation
from identites.fournisseurs.base import Fournisseur

TOLERANCE_HORLOGE = 60
DUREE_CACHE_JWKS = 3600
MAX_AGE_JETON = 24 * 3600


def _cle_cache(fournisseur: Fournisseur) -> str:
    return f"identites:jwks:{fournisseur.code}"


def _jwks(fournisseur: Fournisseur, *, rafraichir: bool = False) -> KeySet:
    donnees = None if rafraichir else cache.get(_cle_cache(fournisseur))
    if donnees is None:
        donnees = http.get_json(fournisseur.url_jwks)
        cache.set(_cle_cache(fournisseur), donnees, DUREE_CACHE_JWKS)
    try:
        return KeySet.import_key_set(donnees)
    except (JoseError, ValueError, KeyError, TypeError):
        cache.delete(_cle_cache(fournisseur))
        raise ErreurFederation("fournisseur_indisponible") from None


def _decoder(fournisseur: Fournisseur, id_token: str) -> Mapping[str, Any]:
    """Signature vérifiée avec une clé du JWKS ; si le `kid` est inconnu (rotation des clés), un seul rafraîchissement."""
    for rafraichir in (False, True):
        try:
            return jwt.decode(id_token, _jwks(fournisseur, rafraichir=rafraichir), algorithms=list(fournisseur.algorithmes)).claims
        except (JoseError, ValueError, KeyError, TypeError):
            continue
    raise ErreurFederation("jeton_invalide")


def valider_id_token(fournisseur: Fournisseur, id_token: str, nonce_attendu: str, *, maintenant: float | None = None) -> Mapping[str, Any]:
    if not isinstance(id_token, str) or not id_token:
        raise ErreurFederation("reponse_incomplete")
    claims = _decoder(fournisseur, id_token)
    maintenant = time.time() if maintenant is None else maintenant
    if not fournisseur.issuer_valide(str(claims.get("iss", "")), claims):
        raise ErreurFederation("jeton_invalide")
    audience = claims.get("aud")
    audiences = audience if isinstance(audience, list) else [audience]
    if fournisseur.client_id() not in audiences:
        raise ErreurFederation("jeton_invalide")
    if len(audiences) > 1 and claims.get("azp") != fournisseur.client_id():
        raise ErreurFederation("jeton_invalide")
    expiration, emis = claims.get("exp"), claims.get("iat")
    if not isinstance(expiration, (int, float)) or expiration + TOLERANCE_HORLOGE < maintenant:
        raise ErreurFederation("jeton_invalide")
    if isinstance(emis, (int, float)) and (emis - TOLERANCE_HORLOGE > maintenant or maintenant - emis > MAX_AGE_JETON):
        raise ErreurFederation("jeton_invalide")
    recu = claims.get("nonce")
    if not nonce_attendu or not isinstance(recu, str) or not _egaux(recu, nonce_attendu):
        raise ErreurFederation("jeton_invalide")
    if not fournisseur.sujet(claims).strip(":") or not claims.get("sub"):
        raise ErreurFederation("jeton_invalide")
    return claims


def _egaux(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode(), b.encode())
