"""Les deux appels réseau vers un fournisseur (échange du code, clés publiques) : HTTPS uniquement, délai court, jamais de corps dans les logs."""
import json
import logging
import urllib.error
import urllib.parse
import urllib.request

from identites.erreurs import ErreurFederation

DELAI_SECONDES = 8
TAILLE_MAX = 256 * 1024
journal = logging.getLogger("identites")


def _lire(requete: urllib.request.Request) -> dict:
    if urllib.parse.urlsplit(requete.full_url).scheme != "https":
        raise ErreurFederation("fournisseur_indisponible")
    try:
        with urllib.request.urlopen(requete, timeout=DELAI_SECONDES) as reponse:  # noqa: S310 - schéma https vérifié ci-dessus
            corps = reponse.read(TAILLE_MAX + 1)
        if len(corps) > TAILLE_MAX:
            raise ValueError("réponse trop grande")
        donnees = json.loads(corps)
    except urllib.error.HTTPError as exc:
        journal.warning("fournisseur : réponse HTTP %s sur %s", exc.code, urllib.parse.urlsplit(requete.full_url).netloc)
        raise ErreurFederation("jeton_invalide" if exc.code in (400, 401) else "fournisseur_indisponible") from None
    except (OSError, ValueError) as exc:  # URLError, délai dépassé, JSON illisible
        journal.warning("fournisseur injoignable ou réponse illisible (%s) sur %s", type(exc).__name__, urllib.parse.urlsplit(requete.full_url).netloc)
        raise ErreurFederation("fournisseur_indisponible") from None
    if not isinstance(donnees, dict):
        raise ErreurFederation("jeton_invalide")
    return donnees


def _requete(url: str, **options) -> urllib.request.Request:
    return urllib.request.Request(url, **options)  # noqa: S310 - le schéma https est exigé dans `_lire`, seule porte d'ouverture


def post_formulaire(url: str, donnees: dict[str, str]) -> dict:
    corps = urllib.parse.urlencode(donnees).encode()
    requete = _requete(url, data=corps, method="POST", headers={
        "Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json", "User-Agent": "xxl-lockimmo-identites"})
    return _lire(requete)


def get_json(url: str) -> dict:
    return _lire(_requete(url, headers={"Accept": "application/json", "User-Agent": "xxl-lockimmo-identites"}))
