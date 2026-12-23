"""Écrans de l'état des lieux (INV-11). Aucune règle ici : `md_etat_lieu.service`."""
from pathlib import Path

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.text import slugify
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from audit.models import Action
from audit.services import record
from core.autorisation import peut
from core.catalogue import DONNEES_LIRE
from core.fichiers import lecture_permise, refuser_lecture, refuser_non_valide, reponse_telechargement
from core.http import forbidden
from core.machine import PermissionRefusee, TransitionRefusee
from core.scope import fiches_de_l_agence
from md_etat_lieu import service
from md_etat_lieu.forms import LeveeForm, OuvertureForm, PhotoForm, PieceForm, ReserveForm
from md_etat_lieu.models import EtatDesLieux, ReserveEtatDesLieux
from md_locative.models import FICHE_CONTRAT_BAIL_locat

LOGIN = "accounts_login"


def _bail(request, pk):
    return get_object_or_404(fiches_de_l_agence(FICHE_CONTRAT_BAIL_locat.objects.all(), request.user), pk=pk)


def _ou_404(fonction, *args):
    try:
        return fonction(*args)
    except service.EtatDesLieuxRefuse:
        raise Http404 from None


@login_required(login_url=LOGIN)
@require_http_methods(["GET", "POST"])
def etats_du_bail(request, pk):
    bail = _bail(request, pk)
    formulaire = OuvertureForm(request.POST or None, initial={"date_constat": timezone.localdate()})
    if request.method == "POST" and formulaire.is_valid():
        try:
            edl, creee = service.preparer(request.user, bail.pk, formulaire.cleaned_data["type"], formulaire.cleaned_data["date_constat"])
        except PermissionRefusee:
            return forbidden(request)
        except service.EtatDesLieuxRefuse as refus:
            formulaire.add_error(None, str(refus))
        else:
            messages.success(request, "État des lieux ouvert." if creee else "Cet état des lieux existait déjà : rien n'a été dupliqué.")
            return redirect("detail_etat_lieux", pk=edl.pk)
    return render(request, "md_etat_lieu/etats_du_bail.html", {"nav_actif": "baux", "bail": bail, "form": formulaire,
                                                              "etats": EtatDesLieux.objects.filter(bail=bail), "comparaison": service.comparer(request.user, bail.pk)})


@login_required(login_url=LOGIN)
@require_GET
def detail_etat_lieux(request, pk):
    edl = _ou_404(service.edl_de_l_agence, request.user, pk)
    return render(request, "md_etat_lieu/detail.html", {"nav_actif": "baux", "edl": edl,
                                                       "pieces": edl.pieces.prefetch_related("photos", "reserves").all(), "brouillon": edl.etat == EtatDesLieux.BROUILLON})


@login_required(login_url=LOGIN)
@require_http_methods(["GET", "POST"])
def piece_etat_lieux(request, pk):
    piece = _ou_404(service.piece_de_l_agence, request.user, pk)
    form_piece = PieceForm(request.POST or None, initial={"constat": piece.constat, "observation": piece.observation}, prefix="p")
    form_photo, form_reserve = PhotoForm(prefix="f"), ReserveForm(prefix="r")
    if request.method == "POST":
        envoi = request.POST.get("envoi")
        try:
            if envoi == "piece":
                form_piece = PieceForm(request.POST, prefix="p")
                if form_piece.is_valid():
                    service.renseigner(request.user, piece.pk, form_piece.cleaned_data["constat"], form_piece.cleaned_data["observation"])
                    messages.success(request, "Constat enregistré.")
                    return redirect("piece_etat_lieux", pk=piece.pk)
            elif envoi == "photo":
                form_photo = PhotoForm(request.POST, request.FILES, prefix="f")
                if form_photo.is_valid():
                    fichier = form_photo.cleaned_data["photo"]
                    _photo, creee = service.ajouter_photo(request.user, piece.pk, fichier.name, fichier.read())
                    messages.success(request, "Photo ajoutée." if creee else "Cette photo était déjà enregistrée.")
                    return redirect("piece_etat_lieux", pk=piece.pk)
            elif envoi == "reserve":
                form_reserve = ReserveForm(request.POST, prefix="r")
                if form_reserve.is_valid():
                    service.ajouter_reserve(request.user, piece.pk, form_reserve.cleaned_data["auteur_role"], form_reserve.cleaned_data["texte"])
                    messages.success(request, "Réserve enregistrée.")
                    return redirect("piece_etat_lieux", pk=piece.pk)
        except PermissionRefusee:
            return forbidden(request)
        except service.EtatDesLieuxRefuse as refus:
            messages.error(request, str(refus))
    return render(request, "md_etat_lieu/piece.html", {"nav_actif": "baux", "piece": piece, "edl": piece.edl, "brouillon": piece.edl.etat == EtatDesLieux.BROUILLON,
                                                      "form_piece": form_piece, "form_photo": form_photo, "form_reserve": form_reserve,
                                                      "photos": piece.photos.all(), "reserves": piece.reserves.all(), "form_levee": LeveeForm(prefix="l")})


@login_required(login_url=LOGIN)
@require_POST
def lever_reserve_etat_lieux(request, pk):
    try:
        reserve = service.lever_reserve(request.user, pk, request.POST.get("l-motif"))
        messages.success(request, "Réserve levée.")
    except PermissionRefusee:
        return forbidden(request)
    except service.ReserveIntrouvable:
        raise Http404 from None
    except service.EtatDesLieuxRefuse as refus:
        reserve = ReserveEtatDesLieux.objects.filter(pk=pk).first()
        if reserve is None:
            raise Http404 from None
        messages.error(request, str(refus))
    return redirect("piece_etat_lieux", pk=reserve.piece_id)


@login_required(login_url=LOGIN)
@require_POST
def valider_etat_lieux(request, pk):
    edl = _ou_404(service.edl_de_l_agence, request.user, pk)
    try:
        service.valider(request.user, edl.pk)
        messages.success(request, "État des lieux validé : le constat ne se modifie plus.")
    except PermissionRefusee:
        return forbidden(request)
    except TransitionRefusee as refus:
        messages.error(request, str(refus))
    return redirect("detail_etat_lieux", pk=edl.pk)


@login_required(login_url=LOGIN)
@require_GET
def exporter_etat_lieux(request, pk):
    if not peut(request.user, DONNEES_LIRE):
        return forbidden(request)
    edl = _ou_404(service.edl_de_l_agence, request.user, pk)
    reponse = HttpResponse(service.csv_de_l_etat(request.user, edl.pk), content_type="text/csv; charset=utf-8")
    reponse["Content-Disposition"] = f'attachment; filename="etat-des-lieux-{edl.type}-{slugify(edl.bail.designation) or edl.bail_id}.csv"'
    record(Action.TELECHARGEMENT_DOCUMENT, request=request, objet_type="etat_des_lieux", objet_id=edl.pk)
    return reponse


@login_required(login_url=LOGIN)
@require_GET
def photo_etat_lieux(request, pk):
    if not lecture_permise(request.user):
        return refuser_lecture(request, "photo_etat_lieux")
    photo = _ou_404(service.photo_de_l_agence, request.user, pk)
    if photo.statut_controle != "valide":
        return refuser_non_valide(request, "photo_etat_lieux")
    try:
        fichier = photo.fichier.open("rb")
    except (FileNotFoundError, ValueError) as erreur:
        raise Http404("Fichier introuvable") from erreur
    record(Action.TELECHARGEMENT_DOCUMENT, request=request, objet_type="photo_etat_lieux", objet_id=photo.pk)
    return reponse_telechargement(fichier, photo.fichier.name, f"photo-{photo.pk}{Path(photo.fichier.name).suffix.lower()}")
