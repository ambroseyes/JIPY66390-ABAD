"""Registre des mandats : mandats de gestion, projets de mandat et propriétaires du compte connecté."""
from datetime import date

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ObjectDoesNotExist
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from accounts.utility.cascade import LIBELLE_CASCADE, texte_cascade
from core.scope import utilisateurs_du_perimetre
from django.views.decorators.http import require_http_methods

from md_locative.models import FICHE_PROPRIETAIRE_locat
from md_reg.forms import AutreInfosForm, MandatForm, ProjetMandatForm, ProprietaireForm
from md_reg.models import FICHE_PROJET_MANDAT
from core.pagination import paginer
from core.listes import ConfigurationListe, appliquer, lire_etat

LOGIN = "accounts_login"

TYPES = {
    True: {
        "nom": "mandat", "pluriel": "Mandats de gestion", "form": MandatForm, "liste": "liste_mandat",
        "ajouter": "add_mandat_reg", "modifier": "modifier_mandat_reg", "supprimer": "supprimer_mandat_reg",
        "enregistre": "Mandat enregistré.", "modifie": "Mandat modifié.", "supprime": "Mandat supprimé.",
        "vide": "Aucun mandat enregistré pour le moment.", "suite": "mandat",
    },
    False: {
        "nom": "projet de mandat", "pluriel": "Projets de mandat", "form": ProjetMandatForm,
        "liste": "liste_projet_mandat", "ajouter": "add_proj_mandat_reg", "modifier": "modifier_proj_mandat_reg",
        "supprimer": "proj_supprimer_mandat_reg", "enregistre": "Projet de mandat enregistré.",
        "modifie": "Projet de mandat modifié.", "supprime": "Projet de mandat supprimé.",
        "vide": "Aucun projet de mandat enregistré pour le moment.", "suite": "projet",
    },
}
SUITES_AUTORISEES = {"mandat": "add_mandat_reg", "projet": "add_proj_mandat_reg"}


LISTE_MANDATS = ConfigurationListe(
    colonnes={"numero": "numero_projet_mandat", "proprietaire": "proprio_mandat__name", "debut": "date_deb", "fin": "date_fin"},
    recherche=("numero_projet_mandat", "proprio_mandat__name"), ordre_par_defaut=("date_fin", "pk"))
LISTE_PROPRIETAIRES = ConfigurationListe(
    colonnes={"nom": "name", "email": "email", "adresse": "adress"}, recherche=("name", "email", "adress"), ordre_par_defaut=("name", "pk"))

def _registre(request, est_mandat):
    """Les mandats (ou les projets) du compte connecté, et seulement les siens."""
    ses_dossiers = FICHE_PROJET_MANDAT.objects.filter(user__in=utilisateurs_du_perimetre(request.user)).select_related("proprio_mandat")
    if est_mandat:
        return ses_dossiers.filter(is_mandat=True)
    return ses_dossiers.filter(Q(is_mandat=False) | Q(is_mandat__isnull=True))


def _charger(request, pk, est_mandat):
    return get_object_or_404(_registre(request, est_mandat), pk=pk)


# -- accueil du module ------------------------------------------------------
@login_required(login_url=LOGIN)
def index_md_reg(request):
    mandats = _registre(request, True)
    return render(request, "md_registre/hub.html", {
        "nav_actif": "mandats",
        "nb_mandats": mandats.count(),
        "nb_expires": mandats.filter(date_fin__lt=date.today()).count(),
        "nb_projets": _registre(request, False).count(),
        "nb_proprietaires": FICHE_PROPRIETAIRE_locat.objects.filter(user__in=utilisateurs_du_perimetre(request.user)).count(),
    })


# -- listes -----------------------------------------------------------------
def _liste(request, est_mandat):
    etat = lire_etat(request, LISTE_MANDATS)
    return render(request, "md_registre/liste.html", {
        "nav_actif": "mandats", "type": TYPES[est_mandat], "est_mandat": est_mandat, "etat_liste": etat,
        "objets": paginer(request, appliquer(_registre(request, est_mandat), LISTE_MANDATS, etat)), "today": date.today(),
    })


@login_required(login_url=LOGIN)
def liste_mandat(request):
    return _liste(request, True)


@login_required(login_url=LOGIN)
def liste_projet_mandat(request):
    return _liste(request, False)


@login_required(login_url=LOGIN)
def index_md_reg_mandats(request):
    return redirect("liste_mandat")


@login_required(login_url=LOGIN)
def index_md_reg_projet_mandats(request):
    return redirect("liste_projet_mandat")


# -- création et modification ----------------------------------------------
def _formulaire(request, instance, est_mandat):
    type_ = TYPES[est_mandat]
    autres = None
    if instance is not None:
        try:
            autres = instance.fiche_autre_infos
        except ObjectDoesNotExist:
            autres = None

    donnees = request.POST if request.method == "POST" else None
    form = type_["form"](donnees, instance=instance, user=request.user)
    autres_form = AutreInfosForm(donnees, instance=autres)

    if request.method == "POST" and form.is_valid() and autres_form.is_valid():
        with transaction.atomic():
            dossier = form.save(commit=False)
            if instance is None:  # l'auteur reste celui qui a créé la fiche
                dossier.user = request.user
            if instance is None or "proprio_mandat" in form.changed_data:  # l'adresse signée ne bouge pas si le propriétaire déménage
                dossier.adress_mandat = dossier.proprio_mandat.adress or ""
            if instance is None:
                dossier.is_mandat = est_mandat
            dossier.save()
            autres_form.instance.projet_mandat = dossier
            autres_form.save()
        messages.success(request, type_["modifie"] if instance else type_["enregistre"])
        return redirect(type_["liste"])

    nom = type_["nom"]
    titre = f"Modifier le {nom} N° {instance.numero_projet_mandat}" if instance else f"Nouveau {nom}"
    return render(request, "md_registre/formulaire.html", {
        "nav_actif": "mandats", "type": type_, "titre": titre, "form": form, "autres_form": autres_form,
        "instance": instance, "nb_proprietaires": form.fields["proprio_mandat"].queryset.count(),
    })


@login_required(login_url=LOGIN)
@require_http_methods(["GET", "POST"])
def add_mandat_reg(request):
    return _formulaire(request, None, True)


@login_required(login_url=LOGIN)
@require_http_methods(["GET", "POST"])
def modifier_mandat_reg(request, pk):
    return _formulaire(request, _charger(request, pk, True), True)


@login_required(login_url=LOGIN)
@require_http_methods(["GET", "POST"])
def add_proj_mandat_reg(request):
    return _formulaire(request, None, False)


@login_required(login_url=LOGIN)
@require_http_methods(["GET", "POST"])
def modifier_proj_mandat_reg(request, pk):
    return _formulaire(request, _charger(request, pk, False), False)


# -- suppression et transformation : confirmation, puis action en POST -------
def _confirmer(request, dossier, est_mandat, *, titre, question, bouton, danger, cascade=False):
    type_ = TYPES[est_mandat]
    return render(request, "md_registre/confirmer.html", {
        "nav_actif": "mandats", "type": type_, "dossier": dossier, "titre": titre, "question": question,
        "bouton": bouton, "danger": danger, "annuler": type_["liste"],
        "cascade": texte_cascade(dossier) if cascade else "", "libelle_cascade": LIBELLE_CASCADE,
    })


def _supprimer(request, pk, est_mandat):
    dossier = _charger(request, pk, est_mandat)
    type_ = TYPES[est_mandat]
    if request.method == "POST":
        dossier.delete()
        messages.success(request, type_["supprime"])
        return redirect(type_["liste"])
    return _confirmer(
        request, dossier, est_mandat, titre=f"Supprimer le {type_['nom']} N° {dossier.numero_projet_mandat}",
        question="Voulez-vous vraiment le supprimer ? Cette action est définitive.", bouton="Supprimer définitivement",
        danger=True, cascade=True)


@login_required(login_url=LOGIN)
@require_http_methods(["GET", "POST"])
def supprimer_mandat_reg(request, pk):
    return _supprimer(request, pk, True)


@login_required(login_url=LOGIN)
@require_http_methods(["GET", "POST"])
def proj_supprimer_mandat_reg(request, pk):
    return _supprimer(request, pk, False)


@login_required(login_url=LOGIN)
@require_http_methods(["GET", "POST"])
def transform_projet_mandat_en_mandat(request, pk):
    projet = _charger(request, pk, False)
    if request.method == "POST":
        projet.is_mandat = True
        projet.save(update_fields=["is_mandat"])
        messages.success(request, "Le projet de mandat est devenu un mandat.")
        return redirect("liste_mandat")
    return _confirmer(
        request, projet, False, titre=f"Transformer le projet N° {projet.numero_projet_mandat} en mandat",
        question="Voulez-vous le transformer en mandat ? Il apparaîtra alors dans la liste des mandats de gestion.",
        bouton="Transformer en mandat", danger=False)


# -- propriétaires ------------------------------------------------------------
@login_required(login_url=LOGIN)
def liste_proprietaires(request):
    etat = lire_etat(request, LISTE_PROPRIETAIRES)
    return render(request, "md_registre/proprietaires.html", {
        "nav_actif": "mandats", "etat_liste": etat,
        "proprietaires": paginer(request, appliquer(FICHE_PROPRIETAIRE_locat.objects.filter(user__in=utilisateurs_du_perimetre(request.user)), LISTE_PROPRIETAIRES, etat)),
    })


@login_required(login_url=LOGIN)
@require_http_methods(["GET", "POST"])
def add_proprietaire(request):
    suite = SUITES_AUTORISEES.get(request.GET.get("suite", ""))
    form = ProprietaireForm(request.POST if request.method == "POST" else None, user=request.user)
    if request.method == "POST" and form.is_valid():
        proprietaire = form.save(commit=False)
        proprietaire.user = request.user
        try:
            with transaction.atomic():
                proprietaire.save()
        except IntegrityError:
            form.add_error("email", "Vous avez déjà un propriétaire avec cette adresse e-mail.")
        else:
            messages.success(request, "Propriétaire enregistré.")
            return redirect(suite or "liste_proprietaires")
    return render(request, "md_registre/proprietaire_form.html", {
        "nav_actif": "mandats", "form": form, "suite": request.GET.get("suite", "") if suite else "",
    })
