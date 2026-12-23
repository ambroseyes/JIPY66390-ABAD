"""Service des médias PUBLICS en développement (SEC-12) : seulement les logos d'extranet (`extranet/`), jamais le reste de MEDIA_ROOT.

Remplace `django.conf.urls.static.static` (qui sert tout MEDIA_ROOT à n'importe qui). Types d'image fixés par liste d'autorisation (ni HTML ni SVG),
`nosniff`, aucun parcours de répertoire. Les documents privés ne passent JAMAIS ici : ils sont sous PRIVATE_MEDIA_ROOT et sortent par des vues contrôlées.
"""
from pathlib import PurePosixPath

from django.conf import settings
from django.http import FileResponse, Http404
from django.urls import re_path
from django.utils._os import SuspiciousFileOperation, safe_join
from django.views.decorators.http import require_GET

PREFIXE_PUBLIC = "extranet"
TYPES_IMAGES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif", ".webp": "image/webp"}


@require_GET
def servir_media_public(request, chemin):
    parties = PurePosixPath(chemin).parts
    type_image = TYPES_IMAGES.get(PurePosixPath(chemin).suffix.lower())
    if len(parties) < 2 or parties[0] != PREFIXE_PUBLIC or ".." in parties or "\\" in chemin or "\x00" in chemin or type_image is None:
        raise Http404
    try:
        fichier = safe_join(settings.MEDIA_ROOT, chemin)
    except (SuspiciousFileOperation, ValueError):
        raise Http404 from None
    try:
        flux = open(fichier, "rb")  # noqa: SIM115 - fermé par FileResponse
    except OSError:
        raise Http404 from None
    reponse = FileResponse(flux, content_type=type_image)
    reponse["X-Content-Type-Options"] = "nosniff"
    reponse["Content-Security-Policy"] = "default-src 'none'; sandbox"
    return reponse


def routes_media_en_debug():
    """Une route seulement quand DEBUG est vrai ; en production, l'application ne sert aucun média (voir docs 16_FILE_SECURITY)."""
    if not settings.DEBUG or not settings.MEDIA_URL or "://" in settings.MEDIA_URL:
        return []
    return [re_path(rf"^{settings.MEDIA_URL.lstrip('/')}(?P<chemin>.*)$", servir_media_public)]
