"""Cache serveur et sessions, choisis par DJANGO_REDIS_URL (D-QA-2). Aucun message d'erreur ne reproduit l'adresse : elle contient le mot de passe.

Sans la variable : cache local au processus et sessions en base (comportement historique). Avec elle : sessions dans Redis, pour qu'une panne de
la base n'empêche pas de lire la session, et que les écrans répondent leur message lisible (503) plutôt que la page 500.
"""
import os
from urllib.parse import urlsplit

CACHE_LOCAL = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
MOTEUR_SESSION_CACHE = "core.session_cache"     # moteur de Django, mais une erreur de Redis remonte (voir ce module)


def session_et_cache_depuis_env(environ=None):
    """(CACHES, SESSION_ENGINE) : `SESSION_ENGINE` vaut None quand Redis n'est pas configuré (le réglage Django par défaut reste alors en place)."""
    environ = os.environ if environ is None else environ
    url = environ.get("DJANGO_REDIS_URL", "").strip()
    if not url:
        return CACHE_LOCAL, None
    try:
        schema = urlsplit(url).scheme.lower()
    except ValueError:
        schema = ""
    if schema not in ("redis", "rediss"):
        raise RuntimeError("DJANGO_REDIS_URL invalide : formes acceptées redis://[:motdepasse@]hôte:port/base, rediss://… (TLS).")
    return {"default": {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": url}}, MOTEUR_SESSION_CACHE
