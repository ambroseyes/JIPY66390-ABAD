"""SEC-13 / SEC-01 (MFA) : lecture des réglages de l'administration sécurisée. Une valeur invalide arrête le démarrage, sans la deviner."""
import os

from src.reglages_session import entier_positif_depuis_env

VARIABLE_MFA = "DJANGO_MFA_ADMIN_OBLIGATOIRE"
VARIABLE_REAUTH = "DJANGO_ADMIN_REAUTH_OBLIGATOIRE"
VARIABLE_INACTIVITE_ADMIN = "DJANGO_SESSION_INACTIVITE_ADMIN_SECONDES"
VARIABLE_VALIDITE_MFA = "DJANGO_MFA_VALIDITE_SECONDES"
VALIDITE_MFA_PAR_DEFAUT = 12 * 3600
INACTIVITE_ADMIN_PAR_DEFAUT = 15 * 60
VALEURS_VRAIES = ("1", "true", "yes", "on")
VALEURS_FAUSSES = ("0", "false", "no", "off")


def _booleen_explicite(nom: str, brut: str) -> bool:
    valeur = brut.strip().lower()
    if valeur in VALEURS_VRAIES:
        return True
    if valeur in VALEURS_FAUSSES:
        return False
    raise RuntimeError(f"{nom} doit valoir true ou false (reçu : {brut!r}).")


def exigence_depuis_env(nom: str, debug: bool, environ=None) -> bool:
    """Vrai par défaut hors développement (deny by default) ; faux par défaut en développement.

    Hors développement, la désactiver explicitement arrête le démarrage : un contrôle d'accès administratif ne se coupe pas par réglage.
    """
    environ = os.environ if environ is None else environ
    brut = environ.get(nom, "").strip()
    if not brut:
        return not debug
    valeur = _booleen_explicite(nom, brut)
    if not valeur and not debug:
        raise RuntimeError(f"{nom}=false est refusé quand DJANGO_DEBUG n'est pas 'true' : le second facteur de l'administration est obligatoire en production.")
    return valeur


def inactivite_admin_depuis_env(environ=None) -> int:
    """Inactivité maximale d'une session d'administration, en secondes (15 minutes par défaut ; 0 refusé)."""
    return entier_positif_depuis_env(VARIABLE_INACTIVITE_ADMIN, INACTIVITE_ADMIN_PAR_DEFAUT, environ)


def validite_mfa_depuis_env(environ=None) -> int:
    """Durée de validité d'une vérification du second facteur, en secondes (12 h par défaut, alignée sur la session)."""
    return entier_positif_depuis_env(VARIABLE_VALIDITE_MFA, VALIDITE_MFA_PAR_DEFAUT, environ)
