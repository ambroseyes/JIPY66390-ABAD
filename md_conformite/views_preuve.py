"""Téléchargement du dossier de preuve (PDF) d'une échéance de conformité.

Lecture seule : tout membre de l'agence, lecture seule comprise, peut le télécharger (c'est une lecture). Le dossier contient des
données de l'agence : jamais mis en cache. Le téléchargement est inscrit dans la piste d'audit, mais SEULEMENT une fois le PDF produit.
"""
import logging

from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.utils.cache import add_never_cache_headers
from django.views.decorators.http import require_GET

from audit.models import Action
from audit.services import record
from md_conformite.dossier_preuve import construire_contenu, rendre_pdf
from md_conformite.views import LOGIN, OBJET_TYPE, _echeances_de_l_agence

logger = logging.getLogger(__name__)


@login_required(login_url=LOGIN)
@require_GET
def dossier_preuve_echeance(request, pk):
    """Une panne de lecture (base) remonte telle quelle : Django répond par la page 500 sans détail et la journalise."""
    echeance = get_object_or_404(_echeances_de_l_agence(request).select_related("regle", "user"), pk=pk)
    contenu = construire_contenu(echeance, timezone.localdate())
    try:
        pdf = rendre_pdf(contenu)
    except Exception:  # noqa: BLE001 - toute panne du rendu : journalisée, puis page d'erreur sans détail, sans événement d'audit
        logger.exception("dossier de preuve : rendu du PDF impossible (échéance %s)", echeance.pk)
        return render(request, "500.html", status=500)
    reponse = HttpResponse(pdf, content_type="application/pdf")
    reponse["Content-Disposition"] = f'attachment; filename="{contenu.nom_fichier}"'
    add_never_cache_headers(reponse)
    record(Action.TELECHARGEMENT_DOCUMENT, request=request, objet_type=OBJET_TYPE, objet_id=echeance.pk,
           details={"type": "dossier_preuve"})
    return reponse
