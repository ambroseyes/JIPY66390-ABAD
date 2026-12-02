"""Points de santé : `/healthz/` (vivacité : l'application répond et sa base est joignable), `/readyz/` (disponibilité : de plus, toutes les
migrations sont appliquées) et `/metrics/` (compteurs, fermé par défaut, jeton obligatoire). Aucun détail technique dans aucune réponse."""
import hmac
import logging

from django.conf import settings
from django.db import Error, connection
from django.db.migrations.executor import MigrationExecutor
from django.http import Http404, HttpResponse, HttpResponseForbidden, JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from core.metriques import rendre_prometheus

logger = logging.getLogger(__name__)


def _base_joignable() -> None:
    connection.ensure_connection()
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")


def migrations_en_attente() -> bool:
    executeur = MigrationExecutor(connection)
    return bool(executeur.migration_plan(executeur.loader.graph.leaf_nodes()))


@require_GET
@never_cache
def healthz(request):
    """200 si la base répond, 503 sinon. Aucun détail dans la réponse : ni hôte, ni identifiant, ni message d'erreur."""
    try:
        _base_joignable()
    except Error:
        logger.exception("contrôle de santé : base de données injoignable")
        return JsonResponse({"status": "unavailable"}, status=503)
    return JsonResponse({"status": "ok"})


@require_GET
@never_cache
def readyz(request):
    """200 seulement si la base répond ET qu'aucune migration n'est en attente (un déploiement à moitié fait ne reçoit pas de trafic)."""
    try:
        _base_joignable()
        en_attente = migrations_en_attente()
    except Error:
        logger.exception("contrôle de disponibilité : base de données injoignable")
        return JsonResponse({"status": "unavailable"}, status=503)
    if en_attente:
        logger.error("contrôle de disponibilité : des migrations ne sont pas appliquées")
        return JsonResponse({"status": "unavailable"}, status=503)
    return JsonResponse({"status": "ok"})


@require_GET
@never_cache
def metrics(request):
    """Compteurs Prometheus. Fermé (404) sans `METRICS_TOKEN` ; sinon `Authorization: Bearer <jeton>` comparé en temps constant."""
    attendu = getattr(settings, "METRICS_TOKEN", "")
    if not attendu:
        raise Http404
    recu = request.headers.get("Authorization", "").removeprefix("Bearer ").strip()
    if not hmac.compare_digest(recu.encode(), attendu.encode()):
        return HttpResponseForbidden("Accès refusé.")
    return HttpResponse(rendre_prometheus(), content_type="text/plain; version=0.0.4; charset=utf-8")
