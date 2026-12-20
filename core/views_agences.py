"""Mes agences (IAM-3, C3b) : voir les agences dont mon compte est membre et choisir celle où je travaille. Jamais une agence dont je ne suis pas membre (404)."""
import logging

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from audit.models import Action
from audit.services import record
from core import services
from core.agence_active import CLE_SESSION_AGENCE
from core.models import Membre
from core.pannes import sans_panne_de_base

LOGIN = "accounts_login"
sans_panne = sans_panne_de_base(logging.getLogger(__name__))


@sans_panne
@login_required(login_url=LOGIN)
@require_GET
def liste(request):
    active = services.organisation_de(request.user)
    adhesions = [{"organisation": adhesion.organisation, "role": adhesion.get_role_display(),
                  "active": active is not None and adhesion.organisation_id == active.pk}
                 for adhesion in services.adhesions_de(request.user)]
    return render(request, "core/mes_agences.html", {"adhesions": adhesions})


@sans_panne
@login_required(login_url=LOGIN)
@require_POST
def choisir(request, organisation_id):
    adhesion = get_object_or_404(Membre.objects.select_related("organisation"), user=request.user, organisation_id=organisation_id)
    precedente = services.organisation_de(request.user)                  # agence active AVANT le choix
    request.session[CLE_SESSION_AGENCE] = adhesion.organisation_id
    if precedente is None or precedente.pk != adhesion.organisation_id:
        # Changer d'agence change les droits et les fiches visibles : l'événement garde l'ancienne et la nouvelle (jamais d'événement si rien ne change).
        record(Action.AGENCE_CHANGEE, request=request, objet_type="organisation", objet_id=adhesion.organisation_id,
               details={"de": precedente.pk if precedente is not None else None, "vers": adhesion.organisation_id})
    messages.success(request, f"Vous travaillez maintenant dans l'agence {adhesion.organisation.nom}.")
    return redirect("index_annones")
