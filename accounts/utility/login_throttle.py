"""Limitation des échecs de connexion, par couple (adresse IP, identifiant).

Le compteur vit dans le cache Django. Avec le cache local par défaut il est propre à chaque processus :
en production avec plusieurs workers, configurer un cache partagé (Redis, Memcached ou base de données)
pour que la limite soit globale. Derrière un proxy, REMOTE_ADDR est celle du proxy : la limite se
réduit alors à l'identifiant.

Si le cache est indisponible, la limitation est suspendue (échec ouvert) et l'erreur est journalisée :
bloquer toutes les connexions à cause d'une panne de cache serait pire que de perdre la limite.

L'identifiant est normalisé et haché dans la clé : le cache ne contient ni adresse e-mail ni mot de passe,
et un identifiant inconnu est limité comme un identifiant existant (pas d'énumération de comptes).
"""
import hashlib
import logging

from django.core.cache import cache

from audit.services import adresse_du_client
from identites import limitation

logger = logging.getLogger("accounts.login_throttle")

MAX_FAILURES = 5
LOCK_SECONDS = 15 * 60
NOM_PLAFOND_COMPTE = "connexion"     # SEC-07 : plafond par compte visé, en plus du couple (adresse, identifiant)


def _key(request, identifier):
    raw = f"{adresse_du_client(request) or ''}|{(identifier or '').strip().lower()}"
    return "login-failures:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()


def is_locked(request, identifier):
    try:
        if cache.get(_key(request, identifier), 0) >= MAX_FAILURES:
            return True
        return limitation.compte_verrouille(NOM_PLAFOND_COMPTE, identifier)
    except Exception:
        logger.exception("cache indisponible : limitation de connexion suspendue")
        return False


def record_failure(request, identifier):
    limitation.noter_echec_compte(NOM_PLAFOND_COMPTE, identifier)
    key = _key(request, identifier)
    try:
        cache.add(key, 0, LOCK_SECONDS)  # crée le compteur avec son délai s'il n'existe pas
        try:
            cache.incr(key)
        except ValueError:  # expiré entre add et incr
            cache.set(key, 1, LOCK_SECONDS)
    except Exception:
        logger.exception("cache indisponible : échec de connexion non comptabilisé")


def reset(request, identifier):
    limitation.oublier_compte(NOM_PLAFOND_COMPTE, identifier)
    try:
        cache.delete(_key(request, identifier))
    except Exception:
        logger.exception("cache indisponible : compteur de connexion non remis à zéro")
