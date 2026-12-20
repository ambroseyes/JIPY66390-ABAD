"""Tableau de bord de la maintenance (MAINT-2) : page en LECTURE SEULE (GET), connexion et droit de lecture de l'agence exigés.

Tout est calculé par `core.maintenance` : la vue n'ajoute aucune règle, elle filtre seulement par niveau et présente. Un bien sans alerte n'a aucun
niveau, et l'absence d'alerte n'est jamais une garantie.
"""
import datetime
import logging
from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import DatabaseError
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from core import taches
from core.autorisation import peut
from core.catalogue import DONNEES_ECRIRE
from core.http import forbidden
from core.machine import TransitionRefusee
from core.maintenance import ATTENTION, ELEVE, INFORMATION, evaluer
from core.maintenance_taches import proposer_depuis_alerte, taches_de_maintenance
from core.pagination import LIGNES_PAR_PAGE, paginer
from core.pannes import MESSAGE_INDISPONIBLE
from core.views_graphe import lecture_seule

logger = logging.getLogger(__name__)
LIBELLES_NIVEAUX = ((ELEVE, "Élevé"), (ATTENTION, "Attention"), (INFORMATION, "Information"))
TACHES_AFFICHEES = 20
NIVEAUX = frozenset(niveau for niveau, _ in LIBELLES_NIVEAUX)


def aujourd_hui():
    return datetime.date.today()


def _sans_panne(vue):
    """Une base indisponible donne un 503 lisible (jamais une trace), l'erreur est journalisée côté serveur."""
    @wraps(vue)
    def enveloppe(request, *args, **kwargs):
        try:
            return vue(request, *args, **kwargs)
        except DatabaseError:
            logger.exception("maintenance : base de données indisponible")
            return HttpResponse(MESSAGE_INDISPONIBLE, status=503, content_type="text/plain; charset=utf-8", headers={"Retry-After": "30"})
    return enveloppe


@_sans_panne
@lecture_seule
def tableau(request):
    evaluation = evaluer(request.user, aujourd_hui())
    niveau = request.GET.get("niveau", "")
    niveau = niveau if niveau in NIVEAUX else ""
    alertes = [alerte for alerte in evaluation.alertes if not niveau or alerte.niveau == niveau]
    page = paginer(request, alertes, LIGNES_PAR_PAGE)
    compte = {code: sum(1 for alerte in evaluation.alertes if alerte.niveau == code) for code in NIVEAUX}
    return render(request, "core/maintenance_tableau.html", {
        "nav_actif": "maintenance", "page": page, "alertes": page.object_list, "niveau": niveau, "total": len(evaluation.alertes),
        "niveaux": tuple((code, libelle, compte[code]) for code, libelle in LIBELLES_NIVEAUX),
        "peut_ecrire": peut(request.user, DONNEES_ECRIRE), "taches": taches_de_maintenance(request.user)[:TACHES_AFFICHEES],
        "insuffisants": evaluation.insuffisants, "non_evaluables": evaluation.non_evaluables})


def _ecriture_requise(vue):
    @login_required(login_url="accounts_login")
    @require_POST
    def enveloppe(request, *args, **kwargs):
        if not peut(request.user, DONNEES_ECRIRE):
            return forbidden(request, "Votre rôle ne permet pas de créer ou de clore une tâche.")
        return vue(request, *args, **kwargs)
    enveloppe.__name__ = vue.__name__
    return enveloppe


@_sans_panne
@_ecriture_requise
def creer_tache(request):
    try:
        _tache, creee = proposer_depuis_alerte(request.user, request.POST.get("code", ""), request.POST.get("cle", ""), date_du_jour=aujourd_hui())
    except LookupError:
        raise Http404 from None
    messages.success(request, "Tâche créée." if creee else "Une tâche existe déjà pour cette alerte.")
    return redirect("maintenance_tableau")


@_sans_panne
@_ecriture_requise
def acquitter_tache(request, pk):
    tache = get_object_or_404(taches_de_maintenance(request.user), pk=pk)
    try:
        taches.acquitter(request.user, tache)
    except TransitionRefusee as refus:
        messages.error(request, str(refus))
    else:
        messages.success(request, "Tâche close : l'alerte n'existe plus après recalcul.")
    return redirect("maintenance_tableau")
