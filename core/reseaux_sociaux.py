"""Liens vers les profils de l'entreprise sur les réseaux sociaux (pied de page des pages d'accès).

Les adresses viennent de l'environnement (`SOCIAL_FACEBOOK_URL`, `SOCIAL_TWITTER_URL`, `SOCIAL_LINKEDIN_URL`, `SOCIAL_INSTAGRAM_URL`) : le code n'en
invente aucune. Une variable absente ou invalide n'affiche rien ; seule une adresse `https` simple (hôte présent, sans identifiants, sans espace, 300
caractères au plus) est acceptée, ce qui écarte `javascript:`, `data:`, `http:` et les adresses relatives au protocole.
"""
from collections.abc import Mapping
from urllib.parse import urlsplit

RESEAUX = (
    ("Facebook", "SOCIAL_FACEBOOK_URL"),
    ("Twitter", "SOCIAL_TWITTER_URL"),
    ("LinkedIn", "SOCIAL_LINKEDIN_URL"),
    ("Instagram", "SOCIAL_INSTAGRAM_URL"),
)
LONGUEUR_MAXIMALE = 300


def _adresse_https_simple(valeur: str) -> bool:
    if not valeur or len(valeur) > LONGUEUR_MAXIMALE or any(c.isspace() for c in valeur):
        return False
    try:
        morceaux = urlsplit(valeur)
        hote = morceaux.hostname
    except ValueError:
        return False
    return morceaux.scheme == "https" and bool(hote) and "@" not in morceaux.netloc


def liens_depuis_environnement(environnement: Mapping[str, str]) -> tuple[tuple[str, str], ...]:
    """((libellé, adresse), …) des réseaux configurés et valides, dans l'ordre fixe de `RESEAUX`."""
    liens = []
    for libelle, variable in RESEAUX:
        adresse = (environnement.get(variable) or "").strip()
        if _adresse_https_simple(adresse):
            liens.append((libelle, adresse))
    return tuple(liens)
