"""SEC-07 : `manage.py check --deploy` avertit (sans jamais empêcher le démarrage) quand la limitation de débit ne peut pas être fiable.

Sans cache partagé, chaque processus compte à part : la limite se multiplie par le nombre de workers. Sans DJANGO_BEHIND_TLS_PROXY derrière un proxy,
tous les clients partagent l'adresse du proxy.
"""
from django.conf import settings
from django.core.checks import Tags, Warning, register

ID_CACHE_PARTAGE = "identites.W001"
ID_PROXY_TLS = "identites.W002"
CACHES_PAR_PROCESSUS = ("locmem", "dummy", "filebased")


def _cache_par_processus() -> bool:
    backend = settings.CACHES.get("default", {}).get("BACKEND", "").lower()
    return any(motif in backend for motif in CACHES_PAR_PROCESSUS)


@register(Tags.security, deploy=True)
def verifier_limitation_deploiement(app_configs, **kwargs):
    if settings.DEBUG:
        return []
    messages = []
    if _cache_par_processus():
        messages.append(Warning(
            "Aucun cache partagé : la limitation de débit est comptée par processus (limite multipliée par le nombre de workers).",
            hint="Définir DJANGO_REDIS_URL (redis://:motdepasse@hôte:6379/0).",
            id=ID_CACHE_PARTAGE,
        ))
    if not settings.BEHIND_TLS_PROXY:
        messages.append(Warning(
            "DJANGO_BEHIND_TLS_PROXY n'est pas activé : derrière un proxy, tous les clients partagent son adresse dans la limitation de débit.",
            hint="Définir DJANGO_BEHIND_TLS_PROXY=true quand un proxy de confiance termine le TLS (et seulement alors).",
            id=ID_PROXY_TLS,
        ))
    return messages
