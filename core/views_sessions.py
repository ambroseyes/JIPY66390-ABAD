"""Mes sessions (IAM-6) : voir où mon compte est connecté, fermer un appareil ou tous les autres. Jamais celles d'autrui (404)."""
import logging

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from core import sessions
from core.models import SessionUtilisateur
from core.pannes import sans_panne_de_base

LOGIN = "accounts_login"
sans_panne = sans_panne_de_base(logging.getLogger(__name__))


@sans_panne
@login_required(login_url=LOGIN)
@require_GET
def liste(request):
    courante = request.session.session_key
    return render(request, "core/sessions_liste.html", {
        "sessions": [{"pk": s.pk, "cree_le": s.cree_le, "actuelle": s.session_key == courante} for s in sessions.lister(request.user)]})


@sans_panne
@login_required(login_url=LOGIN)
@require_POST
def fermer(request, pk):
    session = get_object_or_404(SessionUtilisateur, pk=pk, user=request.user)
    sessions.fermer(session)
    messages.success(request, "Session fermée.")
    return redirect("sessions_liste")


@sans_panne
@login_required(login_url=LOGIN)
@require_POST
def fermer_autres(request):
    nombre = sessions.fermer_toutes(request.user, sauf_cle=request.session.session_key)
    messages.success(request, f"{nombre} autre(s) session(s) fermée(s).")
    return redirect("sessions_liste")
