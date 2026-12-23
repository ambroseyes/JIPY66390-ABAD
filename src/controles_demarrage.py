"""Contrôles de démarrage en production (SEC-03) : refuser (fail secure) plutôt que démarrer avec une valeur d'exemple.

Aucun message ne reproduit une valeur : seulement le nom de la variable et la raison.
"""
import re

LONGUEUR_MIN_CLE = 50
CARACTERES_DISTINCTS_MIN = 12
_EXEMPLE = re.compile(r"(?i)(changer|change.?me|django-insecure|exemple|example|votre|your[_-]|placeholder|secret.?key|"
                      r"mot.?de.?passe|motdepasse|\bpassword\b|xxxx|<[^>]*>|\$\{)")


def verifier_cle_secrete(valeur: str) -> None:
    if _EXEMPLE.search(valeur):
        raise RuntimeError("DJANGO_SECRET_KEY : valeur d'exemple ou de remplissage refusée en production.")
    if len(valeur) < LONGUEUR_MIN_CLE or len(set(valeur)) < CARACTERES_DISTINCTS_MIN:
        raise RuntimeError(f"DJANGO_SECRET_KEY : trop courte ou trop répétitive ({LONGUEUR_MIN_CLE} caractères aléatoires minimum, "
                           f"{CARACTERES_DISTINCTS_MIN} caractères distincts minimum).")


def hotes_autorises(brut) -> list:
    hotes = [h.strip() for h in (brut or "").split(",") if h.strip()]
    if not hotes:
        raise RuntimeError("DJANGO_ALLOWED_HOSTS est obligatoire en production (noms d'hôte séparés par des virgules).")
    if any(h == "*" or h.endswith(".*") for h in hotes):
        raise RuntimeError("DJANGO_ALLOWED_HOSTS : le joker « * » est refusé en production.")
    return hotes


def verifier_choix_base(environ) -> None:
    if not (environ.get("DJANGO_DATABASE_URL", "").strip() or environ.get("DJANGO_SQLITE_PATH", "").strip()):
        raise RuntimeError("Aucune base de données choisie en production : définir DJANGO_DATABASE_URL (ou DJANGO_SQLITE_PATH, choix explicite).")
    url = environ.get("DJANGO_DATABASE_URL", "")
    if url and _EXEMPLE.search(url.split("@", 1)[0]):
        raise RuntimeError("DJANGO_DATABASE_URL : identifiants d'exemple ou de remplissage refusés en production.")
