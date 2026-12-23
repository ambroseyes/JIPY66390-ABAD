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

from abonnements.services import AbonnementRefuseError, verifier_depot
from accounts.utility.confirm_delete import ConfirmDeleteMixin
from audit.models import Action
from audit.services import record
from core.listes import ConfigurationListe, appliquer, lire_etat
from core.pagination import paginer
from core.scope import fiches_de_l_agence
from core.services import organisation_de
from md_conformite.autonomie import cloturer_taches_de
from md_conformite.forms import (
    EcheanceConformiteForm,
    LienRegleForm,
    PieceEcheanceForm,
    RealisationForm,
)
from md_conformite.models import EcheanceConformite
from md_conformite.moteur import Etat, evaluer, regles_proposables
from md_conformite.suite import annoncer_suite, creer_suivante

logger = logging.getLogger(__name__)
LOGIN = "accounts_login"
# Colonnes triables : le statut affiché (« en retard » dépend de la date du jour) et la date de réalisation (valeur absente pour les échéances
# ouvertes, dont la place varie selon la base) ne le sont pas. Recherche : intitulé et notes (texte saisi par l'équipe, rien de secret).
LISTE_ECHEANCES = ConfigurationListe(
    colonnes={"intitule": "intitule", "echeance": "date_echeance", "pieces": "nb_pieces"},
    recherche=("intitule", "notes"), ordre_par_defaut=("date_echeance", "pk"))
NAV = "conformite"
ROUTE_LISTE = "liste_echeances_conformite"
OBJET_TYPE = "md_conformite.echeanceconformite"


def _echeances_de_l_agence(request):
    return fiches_de_l_agence(EcheanceConformite.objects.all(), request.user)


def _echeance_verrouillee(request, pk):
    """L'échéance de l'agence, relue sous verrou, en UNE requête : introuvable ou supprimée entre-temps, c'est un 404.

    Appeler dans une transaction. Contrôle d'agence et verrou ensemble : pas de fenêtre où une suppression concurrente
    transformerait la requête en erreur 500.
    """
    echeance = _echeances_de_l_agence(request).select_for_update().filter(pk=pk).first()
    if echeance is None:
        raise Http404
    return echeance


def _depot_permis(form, user) -> bool:
    """Quotas de l'offre (documents, stockage) : une pièce est un document de la GED et compte comme tel ; un refus s'affiche dans le formulaire, rien n'est stocké."""
    try:
        verifier_depot(organisation_de(user), form.cleaned_data["fichier"].size)
    except AbonnementRefuseError as refus:
        form.add_error(None, str(refus))
        return False
    return True


def _journaliser(request, echeance, operation, **details):
    record(Action.ECHEANCE_CONFORMITE, request=request, objet_type=OBJET_TYPE, objet_id=echeance.pk,
           details={"operation": operation, **details})


@login_required(login_url=LOGIN)
def liste_echeances_conformite(request):
    aujourd_hui = timezone.localdate()
    etat = lire_etat(request, LISTE_ECHEANCES)
    toutes = list(appliquer(_echeances_de_l_agence(request).annotate(nb_pieces=Count("pieces")), LISTE_ECHEANCES, etat))
    if etat.tri:           # colonne choisie : l'ordre demandé s'applique à toutes les échéances
        ordonnees = toutes
    else:                  # sinon : les ouvertes d'abord (la plus proche en tête), puis les faites (la plus récente en tête)
        ouvertes = sorted((e for e in toutes if e.statut == EcheanceConformite.A_FAIRE), key=lambda e: (e.date_echeance, e.pk))
        faites = sorted((e for e in toutes if e.statut == EcheanceConformite.FAIT), key=lambda e: (e.date_realisation, e.pk), reverse=True)
        ordonnees = (*ouvertes, *faites)
    lignes = paginer(request, [(e, e.statut_affiche(aujourd_hui)) for e in ordonnees])
    return render(request, "md_conformite/echeances.html", {
        "nav_actif": NAV, "lignes": lignes, "etat_liste": etat, "EN_RETARD": EcheanceConformite.EN_RETARD, "aujourd_hui": aujourd_hui})


def _libelle_pieces(nombre):
    return f"{nombre} pièce{'s' if nombre > 1 else ''}"


def _regle_perimee(regle, aujourd_hui):
    """Vrai si la règle qui a servi au calcul a été retirée ou n'est plus en vigueur : la date n'est alors plus couverte."""
    if regle is None:
        return False
    return regle.statut != regle.VALIDEE or (regle.valide_au is not None and regle.valide_au < aujourd_hui)


@login_required(login_url=LOGIN)
@require_http_methods(["GET", "POST"])
def detail_echeance_conformite(request, pk):
    """Une échéance, ses pièces (documents de la GED privée) et le dépôt d'une nouvelle pièce."""
    echeance = get_object_or_404(_echeances_de_l_agence(request), pk=pk)
    form = PieceEcheanceForm(request.POST or None, request.FILES if request.method == "POST" else None, user=request.user)
    if request.method == "POST" and form.is_valid() and _depot_permis(form, request.user):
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
        "statut": echeance.statut_affiche(timezone.localdate()), "regle": echeance.regle,
        "regle_perimee": _regle_perimee(echeance.regle, timezone.localdate()),
        "precedente": _echeances_de_l_agence(request).filter(pk=echeance.precedente_id).first() if echeance.precedente_id else None,
        "suivante": _echeances_de_l_agence(request).filter(precedente=echeance).first(),
        "lien_form": LienRegleForm(regles=regles_proposables()), "est_a_faire": echeance.statut == EcheanceConformite.A_FAIRE})


@login_required(login_url=LOGIN)
@require_http_methods(["POST"])
def relier_echeance_regle(request, pk):
    """Calcule la date d'une échéance À FAIRE avec une règle de la matrice, par le moteur fail-closed.

    Si le moteur ne peut pas répondre (règle hors vigueur, ambiguë, incomplète…), RIEN ne change et le motif est expliqué.
    """
    form = LienRegleForm(request.POST, regles=regles_proposables())
    if not form.is_valid():
        get_object_or_404(_echeances_de_l_agence(request), pk=pk)  # une échéance d'une autre agence reste un 404
        messages.error(request, "Choisissez une règle proposée et une date de dernière réalisation valide.")
        return redirect("detail_echeance_conformite", pk=pk)
    choisie, depart = form.cleaned_data["regle"], form.cleaned_data["point_de_depart"]
    with transaction.atomic():
        echeance = _echeance_verrouillee(request, pk)
        if echeance.statut != EcheanceConformite.A_FAIRE:
            messages.error(request, "Une échéance déjà faite ne se recalcule pas : rouvrez-la d'abord.")
            return redirect("detail_echeance_conformite", pk=pk)
        evaluation = evaluer(choisie.code, choisie.profil, depart, timezone.localdate())
        if evaluation.etat != Etat.ECHEANCE_CALCULEE:
            messages.error(request, "Cette règle ne peut pas être appliquée : " + " ".join(evaluation.motifs))
            return redirect("detail_echeance_conformite", pk=pk)
        echeance.regle, echeance.point_de_depart = evaluation.regle, depart
        echeance.date_echeance = evaluation.prochaine_echeance
        echeance.save(update_fields=["regle", "point_de_depart", "date_echeance", "modifie_le"])
    _journaliser(request, echeance, "regle_liee", regle=evaluation.regle.code, version=evaluation.regle.version)
    messages.success(request, "Échéance calculée avec la règle choisie.")
    return redirect("detail_echeance_conformite", pk=pk)


@login_required(login_url=LOGIN)
@require_http_methods(["POST"])
def detacher_echeance_regle(request, pk):
    """Retire le lien avec la règle ; la date calculée reste, et redevient modifiable à la main."""
    with transaction.atomic():
        echeance = _echeance_verrouillee(request, pk)
        if echeance.regle_id is None:
            messages.info(request, "Cette échéance n'a pas de règle appliquée.")
            return redirect("detail_echeance_conformite", pk=pk)
        ancienne = echeance.regle
        echeance.regle = echeance.point_de_depart = None
        echeance.save(update_fields=["regle", "point_de_depart", "modifie_le"])
    _journaliser(request, echeance, "regle_detachee", regle=ancienne.code, version=ancienne.version)
    messages.success(request, "Règle détachée : la date reste, vous pouvez la modifier.")
    return redirect("detail_echeance_conformite", pk=pk)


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
        suite = creer_suivante(request.user, echeance, timezone.localdate())  # même transaction, même verrou
    cloturer_taches_de(request.user, echeance)  # AUTO-7 : secondaire, ne bloque jamais l'échéance
    _journaliser(request, echeance, "faite")
    messages.success(request, "Échéance marquée comme faite.")
    annoncer_suite(request, suite)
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
        pk, precedente = echeance.pk, echeance.precedente_id
        try:
            with transaction.atomic():
                suivante = EcheanceConformite.objects.select_for_update().filter(precedente=echeance).values_list("pk", flat=True).first()
                echeance.delete()
        except IntegrityError:  # une pièce apparue depuis le comptage : la base refuse (RESTRICT), rien n'est perdu
            logger.exception("suppression de l'échéance %s refusée par la base", pk)
            messages.error(request, "Une pièce vient d'être ajoutée à cette échéance : elle n'a pas été supprimée.")
            return redirect("detail_echeance_conformite", pk=pk)
        record(Action.ECHEANCE_CONFORMITE, request=request, objet_type=OBJET_TYPE, objet_id=pk,
               details={"operation": "supprimee", "precedente": precedente, "suivante_detachee": suivante})
        messages.success(request, "Échéance supprimée.")
        if suivante is not None:
            messages.info(request, "L'échéance suivante est conservée mais n'est plus reliée à celle-ci.")
        return redirect(ROUTE_LISTE)
