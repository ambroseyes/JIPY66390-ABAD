"""Échéances de conformité : liste, création, modification, « faite » et « rouvrir », suppression, par agence.

Aucune règle légale ici (voir md_conformite.models). Les actions qui changent le statut sont réservées au POST et relisent
l'échéance sous verrou : deux personnes qui cliquent en même temps ne laissent pas un état incohérent.
"""
import logging

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import IntegrityError, transaction
from django.db.models import Count
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views import View
from django.views.decorators.http import require_http_methods

from accounts.utility.confirm_delete import ConfirmDeleteMixin
from audit.models import Action
from audit.services import record
from core.scope import utilisateurs_du_perimetre
from md_conformite.forms import EcheanceConformiteForm, PieceEcheanceForm, RealisationForm
from md_conformite.models import EcheanceConformite

logger = logging.getLogger(__name__)
LOGIN = "accounts_login"
NAV = "conformite"
ROUTE_LISTE = "liste_echeances_conformite"
OBJET_TYPE = "md_conformite.echeanceconformite"


def _echeances_de_l_agence(request):
    return EcheanceConformite.objects.filter(user__in=utilisateurs_du_perimetre(request.user))


def _echeance_verrouillee(request, pk):
    """L'échéance de l'agence, relue sous verrou, en UNE requête : introuvable ou supprimée entre-temps, c'est un 404.

    Appeler dans une transaction. Contrôle d'agence et verrou ensemble : pas de fenêtre où une suppression concurrente
    transformerait la requête en erreur 500.
    """
    echeance = _echeances_de_l_agence(request).select_for_update().filter(pk=pk).first()
    if echeance is None:
        raise Http404
    return echeance


def _journaliser(request, echeance, operation):
    record(Action.ECHEANCE_CONFORMITE, request=request, objet_type=OBJET_TYPE, objet_id=echeance.pk,
           details={"operation": operation})


@login_required(login_url=LOGIN)
def liste_echeances_conformite(request):
    aujourd_hui = timezone.localdate()
    toutes = list(_echeances_de_l_agence(request).annotate(nb_pieces=Count("pieces")))
    ouvertes = sorted((e for e in toutes if e.statut == EcheanceConformite.A_FAIRE), key=lambda e: (e.date_echeance, e.pk))
    faites = sorted((e for e in toutes if e.statut == EcheanceConformite.FAIT), key=lambda e: (e.date_realisation, e.pk),
                    reverse=True)
    lignes = [(e, e.statut_affiche(aujourd_hui)) for e in (*ouvertes, *faites)]
    return render(request, "md_conformite/echeances.html", {
        "nav_actif": NAV, "lignes": lignes, "EN_RETARD": EcheanceConformite.EN_RETARD, "aujourd_hui": aujourd_hui})


def _libelle_pieces(nombre):
    return f"{nombre} pièce{'s' if nombre > 1 else ''}"


@login_required(login_url=LOGIN)
@require_http_methods(["GET", "POST"])
def detail_echeance_conformite(request, pk):
    """Une échéance, ses pièces (documents de la GED privée) et le dépôt d'une nouvelle pièce."""
    echeance = get_object_or_404(_echeances_de_l_agence(request), pk=pk)
    form = PieceEcheanceForm(request.POST or None, request.FILES if request.method == "POST" else None, user=request.user)
    if request.method == "POST" and form.is_valid():
        piece = form.save(commit=False)
        piece.user, piece.echeance_conformite = request.user, echeance
        try:
            with transaction.atomic():
                piece.save()
        except IntegrityError:
            logger.exception("dépôt d'une pièce refusé par la base (échéance %s)", echeance.pk)
            form.add_error("name", "Un document de ce nom existe déjà dans votre agence.")
        except OSError:
            logger.exception("fichier d'une pièce non enregistré (échéance %s)", echeance.pk)
            form.add_error(None, "Le fichier n'a pas pu être enregistré. Réessayez ; si cela continue, prévenez l'administrateur.")
        else:
            _journaliser(request, echeance, "piece_ajoutee")
            messages.success(request, "Pièce ajoutée.")
            return redirect("detail_echeance_conformite", pk=echeance.pk)
    return render(request, "md_conformite/echeance_detail.html", {
        "nav_actif": NAV, "echeance": echeance, "form": form, "pieces": echeance.pieces.order_by("-id"),
        "statut": echeance.statut_affiche(timezone.localdate())})


def _formulaire(request, echeance):
    form = EcheanceConformiteForm(request.POST or None, instance=echeance)
    if request.method == "POST" and form.is_valid():
        enregistree = form.save(commit=False)
        if echeance is None:
            enregistree.user = request.user
        enregistree.save()
        _journaliser(request, enregistree, "modifiee" if echeance else "creee")
        messages.success(request, "Échéance modifiée." if echeance else "Échéance enregistrée.")
        return redirect(ROUTE_LISTE)
    return render(request, "md_conformite/echeance_form.html", {"nav_actif": NAV, "form": form, "echeance": echeance})


@login_required(login_url=LOGIN)
@require_http_methods(["GET", "POST"])
def add_echeance_conformite(request):
    return _formulaire(request, None)


@login_required(login_url=LOGIN)
@require_http_methods(["GET", "POST"])
def modifier_echeance_conformite(request, pk):
    return _formulaire(request, get_object_or_404(_echeances_de_l_agence(request), pk=pk))


@login_required(login_url=LOGIN)
@require_http_methods(["POST"])
def marquer_echeance_faite(request, pk):
    form = RealisationForm(request.POST)
    if not form.is_valid():
        get_object_or_404(_echeances_de_l_agence(request), pk=pk)  # même réponse qu'une échéance d'une autre agence : 404
        messages.error(request, " ".join(form.errors["date_realisation"]))
        return redirect(ROUTE_LISTE)
    with transaction.atomic():
        echeance = _echeance_verrouillee(request, pk)
        if echeance.statut == EcheanceConformite.FAIT:
            messages.info(request, "Cette échéance est déjà marquée comme faite.")
            return redirect(ROUTE_LISTE)
        echeance.statut, echeance.date_realisation = EcheanceConformite.FAIT, form.cleaned_data["date_realisation"]
        echeance.save(update_fields=["statut", "date_realisation", "modifie_le"])
    _journaliser(request, echeance, "faite")
    messages.success(request, "Échéance marquée comme faite.")
    return redirect(ROUTE_LISTE)


@login_required(login_url=LOGIN)
@require_http_methods(["POST"])
def rouvrir_echeance_conformite(request, pk):
    with transaction.atomic():
        echeance = _echeance_verrouillee(request, pk)
        if echeance.statut == EcheanceConformite.A_FAIRE:
            messages.info(request, "Cette échéance est déjà à faire.")
            return redirect(ROUTE_LISTE)
        echeance.statut, echeance.date_realisation = EcheanceConformite.A_FAIRE, None
        echeance.save(update_fields=["statut", "date_realisation", "modifie_le"])
    _journaliser(request, echeance, "rouverte")
    messages.success(request, "Échéance rouverte : elle est de nouveau à faire.")
    return redirect(ROUTE_LISTE)


class SupprimerEcheanceConformite(ConfirmDeleteMixin, LoginRequiredMixin, View):
    """GET : confirmation sans écriture ; POST : suppression (réservée au gérant par le contrôle des rôles)."""
    libelle = "cette échéance"
    retour = ROUTE_LISTE
    libelle_retour = "Échéances de conformité"
    nav_actif = NAV

    def get_model(self, request, pk):
        try:
            return _echeances_de_l_agence(request).get(pk=pk)
        except EcheanceConformite.DoesNotExist:
            raise Http404 from None

    def extra_details(self, objet):
        nombre = objet.pieces.count()
        return [("Pièces jointes (suppression impossible)", _libelle_pieces(nombre))] if nombre else []

    def post(self, request, pk, *args, **kwargs):
        echeance = self.get_model(request, pk)
        nombre = echeance.pieces.count()
        if nombre:
            messages.error(request, f"Cette échéance a {_libelle_pieces(nombre)} jointe(s) : supprimez-les d'abord dans Documents.")
            return redirect("detail_echeance_conformite", pk=echeance.pk)
        try:
            with transaction.atomic():
                echeance.delete()
        except IntegrityError:  # une pièce apparue depuis le comptage : la base refuse (RESTRICT), rien n'est perdu
            logger.exception("suppression de l'échéance %s refusée par la base", echeance.pk)
            messages.error(request, "Une pièce vient d'être ajoutée à cette échéance : elle n'a pas été supprimée.")
            return redirect("detail_echeance_conformite", pk=echeance.pk)
        messages.success(request, "Échéance supprimée.")
        return redirect(ROUTE_LISTE)
