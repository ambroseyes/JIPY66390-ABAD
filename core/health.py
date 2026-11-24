"""Point de santé pour le conteneur et l'orchestrateur : l'application répond et sa base est joignable."""
import logging

from django.db import Error, connection
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

logger = logging.getLogger(__name__)


@require_GET
@never_cache
def healthz(request):
    """200 si la base répond, 503 sinon. Aucun détail dans la réponse : ni hôte, ni identifiant, ni message d'erreur."""
    try:
        connection.ensure_connection()
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except Error:
        logger.exception("contrôle de santé : base de données injoignable")
        return JsonResponse({"status": "unavailable"}, status=503)
    return JsonResponse({"status": "ok"})
