"""Choix des algorithmes de hachage des mots de passe.

Par défaut : PBKDF2-SHA256 (itérations de Django). `DJANGO_PASSWORD_HASHER=argon2` place Argon2id en tête ; les anciens hachages restent lisibles
et sont réécrits en Argon2id à la prochaine connexion réussie (migration progressive de Django). Argon2 demandé sans la bibliothèque `argon2-cffi` :
le démarrage s'arrête (jamais de repli silencieux sur un autre algorithme).
"""
import importlib.util
import os

PBKDF2 = "django.contrib.auth.hashers.PBKDF2PasswordHasher"
PBKDF2_SHA1 = "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher"
ARGON2 = "django.contrib.auth.hashers.Argon2PasswordHasher"
SCRYPT = "django.contrib.auth.hashers.ScryptPasswordHasher"
VARIABLE = "DJANGO_PASSWORD_HASHER"


def argon2_est_installe() -> bool:
    return importlib.util.find_spec("argon2") is not None


def hacheurs_depuis_env(environ=None, argon2_disponible=None) -> list:
    environ = os.environ if environ is None else environ
    argon2_disponible = argon2_est_installe() if argon2_disponible is None else argon2_disponible
    choix = environ.get(VARIABLE, "").strip().lower() or "pbkdf2"
    if choix == "pbkdf2":
        return [PBKDF2, PBKDF2_SHA1, ARGON2, SCRYPT]
    if choix == "argon2":
        if not argon2_disponible:
            raise RuntimeError(f"{VARIABLE}=argon2 exige la bibliothèque argon2-cffi, absente de l'environnement.")
        return [ARGON2, PBKDF2, PBKDF2_SHA1, SCRYPT]
    raise RuntimeError(f"{VARIABLE} doit valoir 'pbkdf2' ou 'argon2' (reçu : {choix!r}).")
