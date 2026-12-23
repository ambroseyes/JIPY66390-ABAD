"""Lecture des réglages numériques de l'environnement (sessions, limitation par compte) : une valeur invalide arrête le démarrage, sans la deviner."""
import os
import re

VARIABLE_INACTIVITE = "DJANGO_SESSION_INACTIVITE_SECONDES"


def _entier_positif_ou_nul(nom: str, brut: str) -> int:
    try:
        valeur = int(brut)
    except ValueError as exc:
        raise RuntimeError(f"{nom} doit être un entier de secondes positif ou nul (reçu : {brut!r}).") from exc
    if valeur < 0:
        raise RuntimeError(f"{nom} doit être un entier de secondes positif ou nul (reçu : {brut!r}).")
    return valeur


def delai_depuis_env(nom: str, defaut: int, environ=None) -> int:
    """Délai de session en secondes ; `defaut` si la variable est absente ou vide ; 0 explicite = désactivé."""
    environ = os.environ if environ is None else environ
    brut = environ.get(nom, "").strip()
    return _entier_positif_ou_nul(nom, brut) if brut else defaut


def delai_inactivite_depuis_env(environ=None, defaut: int = 0) -> int:
    """Délai d'inactivité de session en secondes ; `defaut` (0 = désactivé) si la variable est absente ou vide."""
    return delai_depuis_env(VARIABLE_INACTIVITE, defaut, environ)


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


def duree_depuis_env(nom: str, defaut: int, environ=None) -> int:
    """Durée en secondes (entier strictement positif) ; défaut si la variable est absente ou vide. Une valeur invalide arrête le démarrage."""
    return entier_positif_depuis_env(nom, defaut, environ)


def domaine_public_depuis_env(environ=None) -> str:
    """Nom de domaine de confiance (sans schéma, chemin, port joker ni espace) servant à bâtir les liens envoyés par e-mail ; vide = non configuré."""
    environ = os.environ if environ is None else environ
    brut = environ.get("DJANGO_DOMAINE_PUBLIC", "").strip().lower()
    if not brut:
        return ""
    if not re.fullmatch(r"[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)*(:[0-9]{1,5})?", brut):
        raise RuntimeError("DJANGO_DOMAINE_PUBLIC doit être un nom de domaine seul, par exemple app.exemple.fr (ni schéma, ni chemin, ni joker).")
    return brut
