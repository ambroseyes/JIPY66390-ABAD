"""Lecture des réglages numériques de l'environnement (sessions, limitation par compte) : une valeur invalide arrête le démarrage, sans la deviner."""
import os

VARIABLE_INACTIVITE = "DJANGO_SESSION_INACTIVITE_SECONDES"


def _entier_positif_ou_nul(nom: str, brut: str) -> int:
    try:
        valeur = int(brut)
    except ValueError as exc:
        raise RuntimeError(f"{nom} doit être un entier de secondes positif ou nul (reçu : {brut!r}).") from exc
    if valeur < 0:
        raise RuntimeError(f"{nom} doit être un entier de secondes positif ou nul (reçu : {brut!r}).")
    return valeur


def delai_inactivite_depuis_env(environ=None) -> int:
    """Délai d'inactivité de session en secondes ; 0 (défaut, ou variable vide) = désactivé."""
    environ = os.environ if environ is None else environ
    brut = environ.get(VARIABLE_INACTIVITE, "").strip()
    return _entier_positif_ou_nul(VARIABLE_INACTIVITE, brut) if brut else 0


def entier_positif_depuis_env(nom: str, defaut: int, environ=None) -> int:
    """Entier strictement positif lu dans l'environnement ; défaut si la variable est absente ou vide (0 refusé : il bloquerait tout)."""
    environ = os.environ if environ is None else environ
    brut = environ.get(nom, "").strip()
    if not brut:
        return defaut
    valeur = _entier_positif_ou_nul(nom, brut)
    if valeur == 0:
        raise RuntimeError(f"{nom} doit être un entier strictement positif (reçu : {brut!r}).")
    return valeur
