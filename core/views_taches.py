"""Écran des tâches de l'agence (AUTO-2) : liste, décisions et réglage des niveaux d'autonomie.

Aucune règle ici : les droits, les gardes et la clôture vérifiée sont ceux du moteur (`core.taches`, `core.autonomie`). Un refus du moteur est
montré en message, jamais contourné. Un identifiant d'une autre agence est un 404.
"""
import logging
from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import DatabaseError
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from core import taches
from core.autonomie import (
    Niveau,
    PermissionRefusee,
    actions_actuelles,
    niveau_effectif,
    plafond,
    regler_niveau,
)
from core.autorisation import peut
from core.catalogue import DONNEES_LIRE, TACHES_CONFIGURER, TACHES_VALIDER
from core.http import forbidden
from core.machine import TransitionRefusee
from core.models import Tache
from core.pagination import paginer
from core.pannes import MESSAGE_INDISPONIBLE
from core.services import organisation_de

logger = logging.getLogger(__name__)
LOGIN = "accounts_login"
DECISIONS = {"valider": taches.valider, "refuser": taches.refuser, "acquitter": taches.acquitter, "annuler": taches.annuler,
             "rouvrir": taches.rouvrir, "reprendre": taches.reprendre}
LIBELLES_NIVEAUX = dict(Tache._meta.get_field("niveau").choices)


def _sans_panne(vue):
    @wraps(vue)
    def enveloppe(request, *args, **kwargs):
        try:
            return vue(request, *args, **kwargs)
        except DatabaseError:
            logger.exception("tâches : base de données indisponible")
            return HttpResponse(MESSAGE_INDISPONIBLE, status=503, content_type="text/plain; charset=utf-8", headers={"Retry-After": "30"})
    return enveloppe


def _lecture(vue):
    @wraps(vue)
    @login_required(login_url=LOGIN)
    def enveloppe(request, *args, **kwargs):
        if not peut(request.user, DONNEES_LIRE):
            return forbidden(request, "Vous n'avez pas accès aux données d'une agence.")
        return vue(request, *args, **kwargs)
    return _sans_panne(enveloppe)


@_lecture
@require_http_methods(["GET"])
def liste(request):
    statut = request.GET.get("statut", "")
    statut = statut if statut in Tache.STATUTS else ""
    elements = taches.taches_de_l_agence(request.user)
    if statut:
        elements = elements.filter(statut=statut)
    return render(request, "core/taches_liste.html", {
        "nav_actif": "taches", "page": paginer(request, elements), "statut": statut, "statuts": Tache.STATUTS,
        "peut_decider": peut(request.user, TACHES_VALIDER), "decisions": tuple(DECISIONS)})


@_lecture
@require_http_methods(["POST"])
def decider(request, pk, decision):
    action = DECISIONS.get(decision)
    if action is None:
        raise Http404
    tache = get_object_or_404(taches.taches_de_l_agence(request.user), pk=pk)
    try:
        action(request.user, tache)
    except TransitionRefusee as refus:
        messages.error(request, str(refus))
    else:
        messages.success(request, "Décision enregistrée.")
    return redirect("taches_liste")


@_lecture
@require_http_methods(["GET", "POST"])
def reglages(request):
    organisation = organisation_de(request.user)
    if request.method == "POST":
        if not peut(request.user, TACHES_CONFIGURER, organisation):
            return forbidden(request, "Seul le gérant règle l'autonomie des actions.")
        try:
            regler_niveau(request.user, organisation, request.POST.get("code", ""), request.POST.get("niveau", ""))
        except (KeyError, ValueError, PermissionRefusee) as refus:
            messages.error(request, "Réglage refusé." if isinstance(refus, KeyError) else str(refus))
        else:
            messages.success(request, "Niveau enregistré.")
        return redirect("taches_reglages")
    lignes = []
    for code, action in sorted(actions_actuelles().items()):
        lignes.append({"code": code, "libelle": action.libelle, "effectif": LIBELLES_NIVEAUX[niveau_effectif(organisation, action).value],
                       "plafond": LIBELLES_NIVEAUX[plafond(action).value], "niveaux": [(n.value, LIBELLES_NIVEAUX[n.value]) for n in Niveau
                       if list(Niveau).index(n) <= list(Niveau).index(plafond(action))]})
    return render(request, "core/taches_reglages.html", {"nav_actif": "taches", "lignes": lignes, "peut_configurer": peut(request.user, TACHES_CONFIGURER, organisation)})
