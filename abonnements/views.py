"""Réception des notifications de paiement (D-SAAS-1) : sans connexion (c'est le fournisseur qui appelle), authentifiée par la signature du fournisseur.

Réponses sans détail technique. Une panne de base répond 503 avec `Retry-After` : le fournisseur réessaiera, et la confirmation est idempotente.
"""
import logging

from django.db import DatabaseError
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from abonnements.models import AbonnementRefuseError
from abonnements.paiement import TAILLE_MAX_NOTIFICATION, PaiementRefuseError, confirmer_paiement, fournisseurs_disponibles
from core.pannes import MESSAGE_INDISPONIBLE

journal = logging.getLogger(__name__)
RETRY_APRES = "30"


@csrf_exempt
@require_POST
def paiement_notification(request, code):
    try:
        fournisseurs = fournisseurs_disponibles()
    except PaiementRefuseError:
        journal.exception("fournisseurs de paiement mal configurés")
        return JsonResponse({"status": "unavailable"}, status=503)
    fournisseur = fournisseurs.get(code)
    if fournisseur is None:
        return JsonResponse({"status": "unknown"}, status=404)
    longueur = request.META.get("CONTENT_LENGTH")
    if (longueur or "").isdigit() and int(longueur) > TAILLE_MAX_NOTIFICATION:
        return JsonResponse({"status": "too_large"}, status=413)
    corps = request.body
    if len(corps) > TAILLE_MAX_NOTIFICATION:
        return JsonResponse({"status": "too_large"}, status=413)
    try:
        notification = fournisseur.lire_notification(corps, request.headers)
        confirmer_paiement(notification, fournisseur.code)
    except PaiementRefuseError as refus:
        journal.warning("notification de paiement refusée (%s) : %s", code, refus)
        return JsonResponse({"status": "refused"}, status=400)
    except AbonnementRefuseError as panne:
        if str(panne) != MESSAGE_INDISPONIBLE:      # le service traduit une panne de base en cette erreur : le fournisseur doit réessayer
            raise
        journal.error("notification de paiement : base de données indisponible")
        return HttpResponse(MESSAGE_INDISPONIBLE, status=503, content_type="text/plain; charset=utf-8", headers={"Retry-After": RETRY_APRES})
    except DatabaseError:
        journal.exception("notification de paiement : base de données indisponible")
        return HttpResponse(MESSAGE_INDISPONIBLE, status=503, content_type="text/plain; charset=utf-8", headers={"Retry-After": RETRY_APRES})
    return JsonResponse({"status": "ok"})
