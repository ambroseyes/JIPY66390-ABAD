"""Écrans de lecture assistée d'un bail (INV-05) : dépôt privé, relecture avec page et extrait source, confirmation explicite. Aucune règle ici : `md_locative.ocr`."""
from pathlib import Path

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.text import slugify
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from audit.models import Action
from audit.services import record
from core.autorisation import peut
from core.catalogue import DONNEES_ECRIRE, DONNEES_LIRE
from core.fichiers import refuser_non_valide, reponse_telechargement
from core.http import forbidden
from core.machine import PermissionRefusee
from core.scope import fiches_de_l_agence
from md_locative import ocr
from md_locative.forms_depot import DepotBailForm
from md_locative.models import ChampBailExtrait, DepotBail, FICHE_CONTRAT_BAIL_locat

LOGIN = "accounts_login"


def _depot_de_l_agence(request, pk):
    return get_object_or_404(fiches_de_l_agence(DepotBail.objects.select_related("bail"), request.user), pk=pk)


@login_required(login_url=LOGIN)
@require_http_methods(["GET", "POST"])
def depot_bail(request, pk):
    bail = get_object_or_404(fiches_de_l_agence(FICHE_CONTRAT_BAIL_locat.objects.all(), request.user), pk=pk)
    if not peut(request.user, DONNEES_ECRIRE):
        return forbidden(request)
    formulaire = DepotBailForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and formulaire.is_valid():
        fichier = formulaire.cleaned_data["fichier"]
        try:
            depot, creee = ocr.deposer(request.user, bail.pk, fichier.name, fichier.read())
        except ocr.DepotRefuse as refus:
            formulaire.add_error("fichier", str(refus))
        except PermissionRefusee:
            return forbidden(request)
        else:
            if not creee:
                messages.info(request, "Ce fichier avait déjà été déposé pour ce bail.")
            return redirect("lecture_bail", pk=depot.pk)
    return render(request, "md_locative/depot_bail.html", {"nav_actif": "baux", "bail": bail, "form": formulaire,
                                                          "taille_max": ocr.settings.GED_TAILLE_MAX_OCTETS // (1024 * 1024)})


@login_required(login_url=LOGIN)
@require_GET
def lecture_bail(request, pk):
    if not peut(request.user, DONNEES_LIRE):
        return forbidden(request)
    depot = _depot_de_l_agence(request, pk)
    champs = [(c, ocr.LIBELLES[c.champ], getattr(depot.bail, c.champ)) for c in depot.champs.all()]
    return render(request, "md_locative/lecture_bail.html", {"nav_actif": "baux", "depot": depot, "champs": champs,
                                                            "peut_ecrire": peut(request.user, DONNEES_ECRIRE)})


def _champ_ou_404(request, pk):
    champ = ChampBailExtrait.objects.filter(depot__in=fiches_de_l_agence(DepotBail.objects.all(), request.user), pk=pk).select_related("depot").first()
    if champ is None:
        raise Http404
    return champ


@login_required(login_url=LOGIN)
@require_POST
def confirmer_champ_bail(request, pk):
    champ = _champ_ou_404(request, pk)
    try:
        if request.POST.get("action") == "rejeter":
            ocr.rejeter(request.user, champ.pk)
            messages.info(request, "Valeur écartée : le bail n'a pas été modifié.")
        else:
            valeur = request.POST.get("valeur")
            ocr.confirmer(request.user, champ.pk, valeur if valeur is not None and valeur.strip() else None)
            messages.success(request, "Valeur confirmée : le bail est mis à jour.")
    except PermissionRefusee:
        return forbidden(request)
    except ocr.DepotRefuse as refus:
        messages.error(request, str(refus))
    return redirect("lecture_bail", pk=champ.depot_id)


@login_required(login_url=LOGIN)
@require_GET
def telecharger_depot_bail(request, pk):
    if not peut(request.user, DONNEES_LIRE):
        return forbidden(request)
    depot = _depot_de_l_agence(request, pk)
    if depot.statut_controle != "valide":
        return refuser_non_valide(request, "md_locative.depotbail")
    try:
        fichier = depot.fichier.open("rb")
    except (FileNotFoundError, ValueError) as erreur:
        raise Http404("Fichier introuvable") from erreur
    record(Action.TELECHARGEMENT_DOCUMENT, request=request, objet_type="md_locative.depotbail", objet_id=depot.pk)
    return reponse_telechargement(fichier, depot.fichier.name, f"{slugify(depot.bail.designation) or 'bail'}{Path(depot.fichier.name).suffix.lower()}")
