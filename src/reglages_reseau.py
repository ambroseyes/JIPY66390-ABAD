"""SEC-05 / SEC-18 : validation au démarrage des réglages réseau de production (hôtes autorisés, HSTS).

Principe « échouer fermé » : une valeur dangereuse ou irréversible arrête le démarrage avec un message clair, elle n'est jamais corrigée en silence.
"""
UN_AN_EN_SECONDES = 31536000  # durée minimale exigée par la liste de préchargement des navigateurs


def hotes_autorises(valeur: str, debug: bool) -> list:
    """Liste blanche des hôtes : séparés par des virgules, espaces retirés.

    Hors développement : liste vide (ou variable absente), joker `*` et jokers finaux (`.*`, `nom.*`) refusés (Host Header Injection).
    """
    hotes = [h.strip() for h in (valeur or '').split(',') if h.strip()]
    if debug:
        return hotes
    if not hotes:
        raise RuntimeError("DJANGO_ALLOWED_HOSTS est obligatoire en production (noms d'hôte séparés par des virgules).")
    if any(h == '*' or h.endswith('.*') for h in hotes):
        raise RuntimeError("DJANGO_ALLOWED_HOSTS : le joker « * » est refusé hors développement (liste blanche d'hôtes obligatoire).")
    return hotes


def hsts_depuis_env(secondes: str, sous_domaines: bool, precharge: bool) -> int:
    """Durée HSTS validée. La durée elle-même est une décision humaine (paliers : 300 s, 86400 s, puis 15768000 s).

    Refusés : durée négative ; préchargement sans durée d'un an au moins ET sans sous-domaines (engagement quasi irréversible).
    """
    try:
        duree = int(secondes)
    except ValueError as exc:
        raise RuntimeError("DJANGO_HSTS_SECONDS doit être un entier (secondes).") from exc
    if duree < 0:
        raise RuntimeError("DJANGO_HSTS_SECONDS ne peut pas être négatif.")
    if precharge and not (duree >= UN_AN_EN_SECONDES and sous_domaines):
        raise RuntimeError("DJANGO_HSTS_PRELOAD exige DJANGO_HSTS_SECONDS >= 31536000 et DJANGO_HSTS_INCLUDE_SUBDOMAINS=true.")
    return duree
