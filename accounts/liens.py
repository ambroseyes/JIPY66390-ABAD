"""Liens absolus envoyés par e-mail : domaine de confiance configuré, schéma https en production."""
from django.conf import settings


def utilise_https(request) -> bool:
    """En développement le schéma suit la requête (http local) ; hors développement c'est toujours https."""
    return True if not settings.DEBUG else request.is_secure()


def domaine_du_lien(request) -> str:
    """DOMAINE_PUBLIC s'il est configuré (obligatoire en production) ; sinon l'hôte de la requête, déjà validé par ALLOWED_HOSTS."""
    return settings.DOMAINE_PUBLIC or request.get_host()


def url_absolue(request, chemin: str) -> str:
    return f"{'https' if utilise_https(request) else 'http'}://{domaine_du_lien(request)}{chemin}"
