"""Écrans « Évolution du compte » et « Organisation » : aperçu en lecture seule, puis application après confirmation explicite (POST, CSRF, case + mot)."""
import logging

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from comptes import droits, registre
from comptes.erreurs import TransformationNonAutoriseeError, TransformationRefuseeError
from comptes.models import EvenementCompte
from comptes.transformations import (
    DepartOrganisation,
    PromotionAdministrateur,
    RattachementOrganisation,
    RevocationInvitation,
    TransfertPropriete,
)
from core import services
from core.http import forbidden
from core.models import Invitation, Membre
from core.pannes import sans_panne_de_base
from identites.limitation import LIMITE_TRANSFERT, limiter

LOGIN = "accounts_login"
sans_panne = sans_panne_de_base(logging.getLogger(__name__))


def _page_evolution(request, organisation, scenario, transformation, erreurs=(), status=200):
    plan = transformation.planifier() if transformation else None
    historique = EvenementCompte.objects.filter(organisation=organisation)[:10]
    contexte = {"organisation": organisation, "scenario": scenario, "plan": plan, "erreurs": erreurs, "historique": historique,
                "saisie": request.POST if request.method == "POST" else {}, "mot": registre.MOT_DE_CONFIRMATION}
    return render(request, "comptes/evolution.html", contexte, status=status)


@sans_panne
@login_required(login_url=LOGIN)
@require_GET
def evolution(request):
    organisation = services.organisation_de(request.user)
    if organisation is None:
        raise Http404
    scenario = registre.scenario_suivant(organisation.type_compte)
    transformation = registre.construire(scenario, auteur=request.user, organisation=organisation, donnees={}) if scenario else None
    return _page_evolution(request, organisation, scenario, transformation)


@sans_panne
@login_required(login_url=LOGIN)
@require_POST
def evolution_appliquer(request, scenario):
    organisation = services.organisation_de(request.user)
    if organisation is None:
        raise Http404
    if scenario != registre.scenario_suivant(organisation.type_compte):
        return _page_evolution(request, organisation, registre.scenario_suivant(organisation.type_compte), None,
                               ("Cette transformation n'est pas possible depuis le type actuel de votre compte.",), status=409)
    transformation = registre.construire(scenario, auteur=request.user, organisation=organisation, donnees=request.POST)
    if not registre.confirmation_donnee(request.POST):
        return _page_evolution(request, organisation, scenario, transformation,
                               (f"Cochez la case et saisissez « {registre.MOT_DE_CONFIRMATION} » pour confirmer : rien n'a été modifié.",), status=400)
    try:
        resultat = transformation.appliquer(motif=request.POST.get("motif", ""))
    except TransformationNonAutoriseeError as refus:
        return forbidden(request, str(refus))
    except TransformationRefuseeError as refus:
        return _page_evolution(request, organisation, scenario, transformation, refus.bloqueurs, status=422)
    messages.success(request, "Votre compte est déjà dans cet état." if resultat.deja_applique else "Votre compte a évolué ; vos données sont inchangées.")
    return redirect("comptes_evolution")


@sans_panne
@login_required(login_url=LOGIN)
@require_GET
def organisation(request):
    agence = services.organisation_de(request.user)
    if agence is None:
        raise Http404
    adhesions = Membre.objects.filter(organisation=agence).select_related("user").order_by("pk")
    moi = next((a for a in adhesions if a.user_id == request.user.pk), None)
    contexte = {"organisation": agence, "adhesions": adhesions, "mon_role": moi.get_role_display() if moi else "",
                "je_suis_gerant": moi is not None and moi.role == "gerant", "profil": getattr(agence, "profil_professionnel", None), "invitations": Invitation.objects.filter(organisation=agence).en_attente(),
                "je_suis_proprietaire": droits.proprietaire_de(agence) == request.user,
                "mot": registre.MOT_DE_CONFIRMATION}
    return render(request, "comptes/organisation.html", contexte)


@sans_panne
@login_required(login_url=LOGIN)
@require_POST
def promouvoir(request, membre_id):
    agence = services.organisation_de(request.user)
    if agence is None:
        raise Http404
    adhesion = get_object_or_404(Membre.objects.select_related("user"), pk=membre_id, organisation=agence)     # jamais un membre d'une autre agence
    if not registre.confirmation_donnee(request.POST):
        messages.error(request, f"Cochez la case et saisissez « {registre.MOT_DE_CONFIRMATION} » pour confirmer : rien n'a été modifié.")
        return redirect("comptes_organisation")
    try:
        PromotionAdministrateur(auteur=request.user, organisation=agence, cible=adhesion.user).appliquer(motif=request.POST.get("motif", ""))
    except TransformationNonAutoriseeError as refus:
        return forbidden(request, str(refus))
    except TransformationRefuseeError as refus:
        messages.error(request, " ".join(refus.bloqueurs))
        return redirect("comptes_organisation")
    messages.success(request, "Le membre est maintenant administrateur ; la promotion est journalisée.")
    return redirect("comptes_organisation")


@sans_panne
@login_required(login_url=LOGIN)
@require_http_methods(["GET", "POST"])
def rejoindre(request, jeton):
    transformation = RattachementOrganisation(auteur=request.user, jeton=jeton)
    contexte = {"plan": transformation.planifier(), "jeton": jeton, "mot": registre.MOT_DE_CONFIRMATION, "erreurs": ()}
    if request.method == "GET":
        return render(request, "comptes/rejoindre.html", contexte)
    if not registre.confirmation_donnee(request.POST):
        contexte["erreurs"] = (f"Cochez la case et saisissez « {registre.MOT_DE_CONFIRMATION} » pour confirmer : rien n'a été modifié.",)
        return render(request, "comptes/rejoindre.html", contexte, status=400)
    try:
        transformation.appliquer(motif="Rattachement par invitation")
    except TransformationNonAutoriseeError as refus:
        return forbidden(request, str(refus))
    except TransformationRefuseeError as refus:
        contexte["erreurs"] = refus.bloqueurs
        return render(request, "comptes/rejoindre.html", contexte, status=422)
    messages.success(request, "Vous avez rejoint l'organisation, sans droit d'administration.")
    return redirect("mes_agences")


def _appliquer_sur_organisation(request, transformation, succes):
    """POST commun : confirmation explicite, application, retour à la page Organisation avec un message (refus = message, rien n'est modifié)."""
    if not registre.confirmation_donnee(request.POST):
        messages.error(request, f"Cochez la case et saisissez « {registre.MOT_DE_CONFIRMATION} » pour confirmer : rien n'a été modifié.")
        return redirect("comptes_organisation")
    try:
        transformation.appliquer(motif=request.POST.get("motif", ""))
    except TransformationNonAutoriseeError as refus:
        return forbidden(request, str(refus))
    except TransformationRefuseeError as refus:
        messages.error(request, " ".join(refus.bloqueurs))
        return redirect("comptes_organisation")
    messages.success(request, succes)
    return redirect("comptes_organisation")


@sans_panne
@login_required(login_url=LOGIN)
@require_POST
def quitter(request):
    agence = services.organisation_de(request.user)
    if agence is None:
        raise Http404
    reponse = _appliquer_sur_organisation(request, DepartOrganisation(auteur=request.user, organisation=agence), "Vous avez quitté l'organisation ; vos données personnelles sont intactes.")
    return redirect("mes_agences") if not Membre.objects.filter(user=request.user, organisation=agence).exists() else reponse


@sans_panne
@login_required(login_url=LOGIN)
@require_POST
@limiter("comptes-transfert", LIMITE_TRANSFERT)
def transferer(request):
    agence = services.organisation_de(request.user)
    if agence is None:
        raise Http404
    adhesion = get_object_or_404(Membre.objects.select_related("user"), pk=request.POST.get("membre_id") or 0, organisation=agence)
    transformation = TransfertPropriete(auteur=request.user, organisation=agence, cible=adhesion.user, mot_de_passe=request.POST.get("mot_de_passe", ""))
    return _appliquer_sur_organisation(request, transformation, "La propriété de l'organisation a été transférée ; le transfert est journalisé.")


@sans_panne
@login_required(login_url=LOGIN)
@require_POST
def revoquer_invitation(request, invitation_id):
    agence = services.organisation_de(request.user)
    if agence is None:
        raise Http404
    get_object_or_404(Invitation, pk=invitation_id, organisation=agence)        # jamais l'invitation d'une autre organisation
    return _appliquer_sur_organisation(request, RevocationInvitation(auteur=request.user, organisation=agence, invitation_id=invitation_id), "Invitation révoquée ; son lien ne fonctionne plus.")


__all__ = ["evolution", "evolution_appliquer", "organisation", "promouvoir", "quitter", "rejoindre", "revoquer_invitation", "transferer"]
