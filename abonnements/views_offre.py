"""Écran « Offre et abonnement » : situation actuelle, comparaison avec une offre cible, confirmation explicite avant application (POST + CSRF).

Aucun paiement n'est effectué ni simulé : un montant dû est enregistré « à régler ». Lecture : tout membre ; changement : gérant uniquement.
"""
import logging
import uuid

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_POST

from abonnements import consommation
from abonnements.cycle_de_vie import renouveler, resilier
from abonnements.formule import appliquer, evaluer
from abonnements.models import Abonnement, AbonnementRefuseError, Plan
from abonnements.paiement import PaiementRefuseError, fournisseurs_disponibles
from abonnements.services import date_du_jour
from core import services
from core.autorisation import peut
from core.catalogue import EQUIPE_GERER
from core.http import forbidden
from core.pannes import sans_panne_de_base

LOGIN = "accounts_login"
sans_panne = sans_panne_de_base(logging.getLogger(__name__))


def _fournisseur_connecte() -> bool:
    try:
        return any(code != "manuel" for code in fournisseurs_disponibles())
    except PaiementRefuseError:
        return False


def _contexte(request, organisation, cible_code: str | None, erreur: str = "", confirmation_manquante: bool = False) -> dict:
    abonnement = Abonnement.objects.select_related("plan", "plan_suivant").filter(organisation=organisation).first()
    plans = list(Plan.objects.filter(actif=True).order_by("rang", "prix_mensuel"))
    cible = next((p for p in plans if p.code == cible_code), None)
    evaluation = evaluer(organisation, cible, date_du_jour()) if cible is not None else None
    plan_actuel = abonnement.plan if abonnement else None
    return {
        "abonnement": abonnement, "plan_actuel": plan_actuel, "plans": plans, "cible": cible, "evaluation": evaluation, "erreur": erreur,
        "confirmation_manquante": confirmation_manquante, "cle": uuid.uuid4().hex,
        "lignes": consommation.lignes(organisation, plan_actuel) if plan_actuel else [],
        "peut_changer": peut(request.user, EQUIPE_GERER, organisation), "fournisseur_connecte": _fournisseur_connecte(),
    }


@sans_panne
@login_required(login_url=LOGIN)
@require_GET
def offre(request):
    organisation = services.organisation_de(request.user)
    if organisation is None:
        return forbidden(request, "Aucune agence n'est associée à votre compte.")
    return render(request, "abonnements/offre.html", _contexte(request, organisation, request.GET.get("cible")))


@sans_panne
@login_required(login_url=LOGIN)
@require_POST
def changer(request):
    organisation = services.organisation_de(request.user)
    if organisation is None or not peut(request.user, EQUIPE_GERER, organisation):
        return forbidden(request, "Seul le gérant de l'agence peut changer de formule.")
    cible_code = request.POST.get("cible", "")
    if request.POST.get("confirmer") != "1":
        return render(request, "abonnements/offre.html", _contexte(request, organisation, cible_code, confirmation_manquante=True))
    plan = Plan.objects.filter(code=cible_code).first()
    if plan is None:
        return render(request, "abonnements/offre.html", _contexte(request, organisation, None, erreur="Formule inconnue."), status=400)
    try:
        resultat = appliquer(organisation, plan, request.user, request.POST.get("cle", ""), date_du_jour())
    except AbonnementRefuseError as refus:
        return render(request, "abonnements/offre.html", _contexte(request, organisation, cible_code, erreur=str(refus)), status=400)
    c = resultat.changement
    if c.transition:
        messages.success(request, f"Changement enregistré : la formule {plan.nom} s'appliquera le {c.effectif_le:%d/%m/%Y}. Aucune donnée n'est supprimée.")
    elif c.reglement == c.A_REGLER:
        messages.success(request, f"Formule {plan.nom} activée. Montant calculé : {c.frais} € à régler — aucun paiement n'a été effectué.")
    else:
        messages.success(request, f"Formule {plan.nom} activée. Aucun frais n'est dû.")
    return redirect("offre_abonnement")


def _cycle(request, action, succes: str):
    organisation = services.organisation_de(request.user)
    if organisation is None or not peut(request.user, EQUIPE_GERER, organisation):
        return forbidden(request, "Seul le gérant de l'agence peut résilier ou renouveler l'abonnement.")
    if request.POST.get("confirmer") != "1":
        return render(request, "abonnements/offre.html", _contexte(request, organisation, None, erreur="Cochez la case de confirmation pour continuer."), status=400)
    try:
        action(organisation, request.user)
    except AbonnementRefuseError as refus:
        return render(request, "abonnements/offre.html", _contexte(request, organisation, None, erreur=str(refus)), status=400)
    messages.success(request, succes)
    return redirect("offre_abonnement")


@sans_panne
@login_required(login_url=LOGIN)
@require_POST
def resilier_vue(request):
    return _cycle(request, lambda o, u: resilier(o, u, request.POST.get("motif", ""), date_du_jour()),
                  "Abonnement résilié. Vos données sont conservées et restent consultables en lecture seule ; vous pouvez le renouveler à tout moment.")


@sans_panne
@login_required(login_url=LOGIN)
@require_POST
def renouveler_vue(request):
    return _cycle(request, lambda o, u: renouveler(o, u, date_du_jour()),
                  "Abonnement renouvelé. Aucun paiement n'a été effectué par cette opération : le règlement éventuel se convient hors plateforme.")
