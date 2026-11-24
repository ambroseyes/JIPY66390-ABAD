"""Locataires : liste, création, modification, suppression, toujours dans le périmètre de l'agence."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import IntegrityError, transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View
from django.views.decorators.http import require_http_methods

from accounts.utility.confirm_delete import ConfirmDeleteMixin
from core.scope import utilisateurs_du_perimetre
from md_locative.forms import LocataireForm
from md_locative.models import FICHE_LOCATAIRE_locat

LOGIN = "accounts_login"
NAV = "locataires"
DUPLICATE_MESSAGE = "Un locataire de votre agence a déjà cette adresse e-mail."


def _locataires_de_l_agence(request):
    return FICHE_LOCATAIRE_locat.objects.filter(user__in=utilisateurs_du_perimetre(request.user))


@login_required(login_url=LOGIN)
def liste_locataires(request):
    locataires = _locataires_de_l_agence(request).order_by("name", "pk")
    return render(request, "md_locative/locataires.html", {"nav_actif": NAV, "locataires": locataires})


def _formulaire(request, locataire):
    form = LocataireForm(request.POST or None, instance=locataire, user=request.user)
    if request.method == "POST" and form.is_valid():
        enregistre = form.save(commit=False)
        if locataire is None:
            enregistre.user = request.user
        try:
            with transaction.atomic():
                enregistre.save()
        except IntegrityError:
            # Course entre deux envois simultanés : la contrainte de la base a refusé le doublon.
            form.add_error("email", DUPLICATE_MESSAGE)
        else:
            messages.success(request, "Locataire modifié." if locataire else "Locataire enregistré.")
            return redirect("liste_locataires")
    return render(request, "md_locative/locataire_form.html", {"nav_actif": NAV, "form": form, "locataire": locataire})


@login_required(login_url=LOGIN)
@require_http_methods(["GET", "POST"])
def add_locataire(request):
    return _formulaire(request, None)


@login_required(login_url=LOGIN)
@require_http_methods(["GET", "POST"])
def modifier_locataire(request, pk):
    return _formulaire(request, get_object_or_404(_locataires_de_l_agence(request), pk=pk))


class SupprimerLocataire(ConfirmDeleteMixin, LoginRequiredMixin, View):
    """GET : confirmation sans écriture ; POST : suppression (réservée au gérant par le contrôle des rôles)."""
    libelle = "ce locataire"
    retour = "liste_locataires"
    libelle_retour = "Locataires"
    nav_actif = NAV

    def get_model(self, request, pk):
        try:
            return _locataires_de_l_agence(request).get(pk=pk)
        except FICHE_LOCATAIRE_locat.DoesNotExist:
            raise Http404 from None

    def post(self, request, pk, *args, **kwargs):
        self.get_model(request, pk).delete()
        messages.success(request, "Locataire supprimé.")
        return redirect("liste_locataires")
