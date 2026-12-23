"""Plafond des tentatives de second facteur et de ré-authentification, par compte (compteur en cache).

ÉCHEC FERMÉ : si le cache est indisponible, le compte est traité comme verrouillé (contrairement à la limitation de connexion,
choix documenté d'échec ouvert) : un second facteur sans plafond se force par essais successifs.
"""
import logging

from django.core.cache import cache

logger = logging.getLogger("securite.limitation")

MAX_ECHECS = 5
VERROU_SECONDES = 15 * 60


def _cle(nom: str, user_id) -> str:
    return f"securite:{nom}:{int(user_id)}"


def verrouille(nom: str, user_id) -> bool:
    try:
        return cache.get(_cle(nom, user_id), 0) >= MAX_ECHECS
    except Exception:  # noqa: BLE001 - échec fermé
        logger.exception("cache indisponible : %s refusé par prudence", nom)
        return True


def noter_echec(nom: str, user_id) -> None:
    cle = _cle(nom, user_id)
    try:
        cache.add(cle, 0, VERROU_SECONDES)
        try:
            cache.incr(cle)
        except ValueError:
            cache.set(cle, 1, VERROU_SECONDES)
    except Exception:  # noqa: BLE001
        logger.exception("cache indisponible : échec %s non comptabilisé", nom)


def oublier(nom: str, user_id) -> None:
    try:
        cache.delete(_cle(nom, user_id))
    except Exception:  # noqa: BLE001
        logger.exception("cache indisponible : compteur %s non remis à zéro", nom)
