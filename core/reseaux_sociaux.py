"""Liens vers les profils de l'entreprise sur les réseaux sociaux (pied de page de l'application et des pages d'accès).

Les adresses viennent de l'environnement (`SOCIAL_FACEBOOK_URL`, `SOCIAL_TWITTER_URL`, `SOCIAL_LINKEDIN_URL`, `SOCIAL_INSTAGRAM_URL`, `SOCIAL_YOUTUBE_URL`) :
le code n'en invente aucune. Une variable absente ou invalide n'affiche rien ; seule une adresse `https` simple (hôte présent, sans identifiants, sans espace,
300 caractères au plus) dont l'hôte est EXACTEMENT l'un de ceux du réseau est acceptée : cela écarte `javascript:`, `data:`, `http:`, les adresses relatives
au protocole, et une adresse qui mènerait ailleurs que chez le réseau annoncé (une valeur d'environnement mal collée ne devient pas un lien trompeur).
"""
from collections.abc import Mapping
from urllib.parse import urlsplit

RESEAUX = (
    ("Facebook", "SOCIAL_FACEBOOK_URL"),
    ("Twitter", "SOCIAL_TWITTER_URL"),
    ("LinkedIn", "SOCIAL_LINKEDIN_URL"),
    ("Instagram", "SOCIAL_INSTAGRAM_URL"),
    ("YouTube", "SOCIAL_YOUTUBE_URL"),
)
HOTES = {
    "Facebook": frozenset({"facebook.com", "www.facebook.com"}),
    "Twitter": frozenset({"twitter.com", "www.twitter.com", "x.com", "www.x.com"}),
    "LinkedIn": frozenset({"linkedin.com", "www.linkedin.com"}),
    "Instagram": frozenset({"instagram.com", "www.instagram.com"}),
    "YouTube": frozenset({"youtube.com", "www.youtube.com"}),
}
LONGUEUR_MAXIMALE = 300


def _adresse_https_simple(valeur: str, hotes: frozenset[str]) -> bool:
    if not valeur or len(valeur) > LONGUEUR_MAXIMALE or any(c.isspace() for c in valeur):
        return False
    try:
        morceaux = urlsplit(valeur)
        hote = morceaux.hostname
    except ValueError:
        return False
    return morceaux.scheme == "https" and hote in hotes and "@" not in morceaux.netloc and morceaux.port in (None, 443)


def liens_depuis_environnement(environnement: Mapping[str, str]) -> tuple[tuple[str, str], ...]:
    """((libellé, adresse), …) des réseaux configurés et valides, dans l'ordre fixe de `RESEAUX`."""
    liens = []
    for libelle, variable in RESEAUX:
        adresse = (environnement.get(variable) or "").strip()
        if _adresse_https_simple(adresse, HOTES[libelle]):
            liens.append((libelle, adresse))
    return tuple(liens)
