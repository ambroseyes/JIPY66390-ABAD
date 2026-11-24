"""Locataires : liste, création, modification, suppression, toujours dans le périmètre de l'agence."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import IntegrityError, transaction
from django.db.models import Count
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from accounts.utility.confirm_delete import ConfirmDeleteMixin
from core.scope import utilisateurs_du_perimetre
from md_GED.models import FICHE_DOCUMENT
from md_locative.forms import BailForm, LocataireForm
from md_locative.models import FICHE_CONTRAT_BAIL_locat, FICHE_LOCATAIRE_locat

LOGIN = "accounts_login"
NAV = "locataires"
DUPLICATE_MESSAGE = "Un locataire de votre agence a déjà cette adresse e-mail."


def _locataires_de_l_agence(request):
    return FICHE_LOCATAIRE_locat.objects.filter(user__in=utilisateurs_du_perimetre(request.user))


@login_required(login_url=LOGIN)
def liste_locataires(request):
    locataires = (_locataires_de_l_agence(request)
                  .annotate(nb_baux=Count("baux", distinct=True) + Count("baux_en_colocation", distinct=True))
                  .order_by("name", "pk"))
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


def _baux_du_locataire(locataire):
    """Les références des baux qui le lient (principal ou colocataire), terminés compris."""
    liens = FICHE_CONTRAT_BAIL_locat.objects.filter(locataire=locataire) | \
        FICHE_CONTRAT_BAIL_locat.objects.filter(colocataires=locataire)
    return sorted(set(liens.values_list("designation", flat=True)))


class SupprimerLocataire(ConfirmDeleteMixin, LoginRequiredMixin, View):
    """GET : confirmation sans écriture ; POST : suppression (réservée au gérant par le contrôle des rôles).

    Refusée tant qu'un bail (même terminé) relie ce locataire : l'historique d'un bail ne disparaît pas en silence.
    """
    libelle = "ce locataire"
    retour = "liste_locataires"
    libelle_retour = "Locataires"
    nav_actif = NAV

    def get_model(self, request, pk):
        try:
            return _locataires_de_l_agence(request).get(pk=pk)
        except FICHE_LOCATAIRE_locat.DoesNotExist:
            raise Http404 from None

    def extra_details(self, objet):
        baux = _baux_du_locataire(objet)
        return [("Baux liés (suppression impossible)", ", ".join(baux))] if baux else []

    def post(self, request, pk, *args, **kwargs):
        locataire = self.get_model(request, pk)
        baux = _baux_du_locataire(locataire)
        if baux:
            messages.error(request, "Ce locataire est lié aux baux " + ", ".join(baux)
                           + " : supprimez ou modifiez ces baux avant de le supprimer.")
            return redirect("liste_locataires")
        locataire.delete()
        messages.success(request, "Locataire supprimé.")
        return redirect("liste_locataires")


# -- baux -----------------------------------------------------------------------------------------------------------
def _baux_de_l_agence(request):
    return FICHE_CONTRAT_BAIL_locat.objects.filter(user__in=utilisateurs_du_perimetre(request.user))


@login_required(login_url=LOGIN)
def liste_baux(request):
    aujourd_hui = timezone.localdate()
    baux = (_baux_de_l_agence(request).select_related("locataire", "proprietaire")
            .prefetch_related("colocataires").order_by("designation", "pk"))
    lignes = [{"bail": bail, "statut": bail.statut(aujourd_hui)} for bail in baux]
    return render(request, "md_locative/baux.html", {"nav_actif": "baux", "lignes": lignes})


def _formulaire_bail(request, bail):
    form = BailForm(request.POST or None, instance=bail, user=request.user)
    if request.method == "POST" and form.is_valid():
        enregistre = form.save(commit=False)
        if bail is None:
            enregistre.user = request.user
        try:
            with transaction.atomic():
                enregistre.save()
                form.save_m2m()
        except IntegrityError:
            # Course entre deux envois : la contrainte de la base a refusé la référence en double.
            form.add_error("designation", "Un bail de votre agence a déjà cette référence.")
        else:
            messages.success(request, "Bail modifié." if bail else "Bail enregistré.")
            return redirect("liste_baux")
    return render(request, "md_locative/bail_form.html", {"nav_actif": "baux", "form": form, "bail": bail})


@login_required(login_url=LOGIN)
@require_http_methods(["GET", "POST"])
def add_bail(request):
    return _formulaire_bail(request, None)


@login_required(login_url=LOGIN)
@require_http_methods(["GET", "POST"])
def modifier_bail(request, pk):
    return _formulaire_bail(request, get_object_or_404(_baux_de_l_agence(request), pk=pk))


class SupprimerBail(ConfirmDeleteMixin, LoginRequiredMixin, View):
    """GET : confirmation ; POST : suppression, refusée si des documents sont rattachés (ils pointent vers le bail)."""
    libelle = "ce bail"
    retour = "liste_baux"
    libelle_retour = "Baux"
    nav_actif = "baux"

    def get_model(self, request, pk):
        try:
            return _baux_de_l_agence(request).get(pk=pk)
        except FICHE_CONTRAT_BAIL_locat.DoesNotExist:
            raise Http404 from None

    def post(self, request, pk, *args, **kwargs):
        bail = self.get_model(request, pk)
        documents = FICHE_DOCUMENT.objects.filter(bail=bail).count()
        if documents:
            messages.error(request, f"Ce bail a {documents} document(s) rattaché(s) : détachez-les ou supprimez-les d'abord.")
            return redirect("liste_baux")
        bail.delete()
        messages.success(request, "Bail supprimé.")
        return redirect("liste_baux")
