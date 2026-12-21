"""Écrans en lecture seule du journal des règlements : relevé sur une période et rapprochement avec les cumuls (D-FIN-6)."""
import logging
from decimal import Decimal, InvalidOperation

from urllib.parse import urlencode

from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, HttpResponseBadRequest, HttpResponseNotFound
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_GET
from openpyxl.utils.exceptions import IllegalCharacterError

from core.autorisation import peut
from core.catalogue import DONNEES_LIRE
from core.http import forbidden
from core.models import Organisation
from core.periode import lire_periode
from md_locative.export_releve import csv_du_releve, xlsx_du_releve
from md_locative.export_releve_pdf import pdf_du_releve
from md_locative.models import FICHE_BIEN_LOCATIVE_locat, FICHE_CONTRAT_BAIL_locat, MouvementLoyer
from md_locative.releve_devises import totaux_par_devise
from md_locative.reglements import BailIntrouvable, ReglementRefuseError, ReleveInvalide, rapprocher, releve
from md_locative.tresorerie import previsionnel
from core.scope import fiches_de_l_agence

journal = logging.getLogger(__name__)
TYPE_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
MESSAGE_EXPORT_IMPOSSIBLE = "Ce relevé ne peut pas être exporté dans ce format : une valeur enregistrée n'y est pas écrivable. Rien n'a été modifié ; contactez le support."


SENS_VALIDES = {MouvementLoyer.REGLEMENT, MouvementLoyer.ANNULATION}


def lire_filtres(parametres):
    """`(bail_pk, sens, erreur)` : les filtres du relevé, communs à l'écran et aux trois exports (une seule lecture, donc un seul périmètre)."""
    brut_bail, sens = (parametres.get("bail") or "").strip(), (parametres.get("sens") or "").strip() or None
    if sens is not None and sens not in SENS_VALIDES:
        return None, None, "La nature de mouvement demandée est inconnue."
    if brut_bail and not brut_bail.isdigit():
        return None, None, "Ce filtre de bail ne correspond à rien dans votre agence."
    return (int(brut_bail) if brut_bail else None), sens, None


def _parametres_actifs(request):
    """Les filtres du relevé tels que l'écran les a reçus, pour que les liens d'export reprennent exactement le même périmètre."""
    debut, fin, _ = lire_periode(request.GET)
    actifs = {"debut": debut.isoformat(), "fin": fin.isoformat()}
    actifs.update({nom: request.GET[nom] for nom in ("bail", "sens") if request.GET.get(nom)})
    return urlencode(actifs)


@login_required(login_url="accounts_login")
@require_GET
def releve_reglements(request):
    if not peut(request.user, DONNEES_LIRE):
        return forbidden(request)
    debut, fin, erreur = lire_periode(request.GET)
    bail_pk, sens, erreur_filtre = lire_filtres(request.GET)
    erreur = erreur or erreur_filtre
    resultat, totaux = None, ()
    if erreur is None:
        try:
            resultat = releve(request.user, debut, fin, bail_pk=bail_pk, sens=sens)
            totaux = totaux_par_devise(resultat)
        except ReglementRefuseError as refus:
            erreur = str(refus)
    baux = fiches_de_l_agence(FICHE_CONTRAT_BAIL_locat.objects.all(), request.user).order_by("designation")
    return render(request, "md_locative/releve_reglements.html", {
        "releve": resultat, "totaux": totaux, "debut": debut, "fin": fin, "erreur": erreur, "baux": baux, "bail_choisi": request.GET.get("bail", ""),
        "sens_choisi": request.GET.get("sens", ""), "parametres": _parametres_actifs(request)})


@login_required(login_url="accounts_login")
@require_GET
def rapprochement_reglements(request):
    if not peut(request.user, DONNEES_LIRE):
        return forbidden(request)
    ecarts, erreur = (), None
    try:
        ecarts = rapprocher(request.user)
    except ReglementRefuseError as refus:
        erreur = str(refus)
    return render(request, "md_locative/rapprochement_reglements.html", {"ecarts": ecarts, "erreur": erreur})


def _releve_ou_refus(request):
    """`(releve, None)` ou `(None, réponse)` : droit de lecture, période valide et service disponible, dans cet ordre. Commun à tous les formats."""
    if not peut(request.user, DONNEES_LIRE):
        return None, forbidden(request)
    debut, fin, erreur = lire_periode(request.GET)
    bail_pk, sens, erreur_filtre = lire_filtres(request.GET)
    erreur = erreur or erreur_filtre
    if erreur is not None:
        return None, HttpResponseBadRequest(erreur, content_type="text/plain; charset=utf-8")
    try:
        return releve(request.user, debut, fin, bail_pk=bail_pk, sens=sens), None
    except BailIntrouvable as refus:
        return None, HttpResponseNotFound(str(refus), content_type="text/plain; charset=utf-8")
    except ReleveInvalide as refus:
        return None, HttpResponseBadRequest(str(refus), content_type="text/plain; charset=utf-8")
    except ReglementRefuseError as refus:   # vraie panne (base indisponible) : à réessayer
        return None, HttpResponse(str(refus), status=503, content_type="text/plain; charset=utf-8", headers={"Retry-After": "30"})


def _telechargement(request, resultat, fabriquer, type_mime, extension):
    """Met en forme `resultat` avec `fabriquer`. Une valeur impossible à écrire dans ce format : 500 lisible, détail au journal seulement."""
    try:
        contenu = fabriquer(resultat)
    except (UnicodeEncodeError, IllegalCharacterError):
        journal.exception("Export du relevé impossible (%s) : valeur non écrivable dans ce format (utilisateur %s)", extension, request.user.pk)
        return HttpResponse(MESSAGE_EXPORT_IMPOSSIBLE, status=500, content_type="text/plain; charset=utf-8")
    debut, fin, _ = lire_periode(request.GET)
    reponse = HttpResponse(contenu, content_type=type_mime)
    reponse["Content-Disposition"] = f'attachment; filename="releve-reglements-{debut.isoformat()}-{fin.isoformat()}.{extension}"'
    return reponse


@login_required(login_url="accounts_login")
@require_GET
def releve_reglements_csv(request):
    """Le relevé de l'écran, en CSV : mêmes lignes et mêmes totaux (ceux du service `releve`), même périmètre d'agence."""
    resultat, refus = _releve_ou_refus(request)
    return refus or _telechargement(request, resultat, csv_du_releve, "text/csv; charset=utf-8", "csv")


@login_required(login_url="accounts_login")
@require_GET
def releve_reglements_xlsx(request):
    """Le même relevé, en classeur Excel : montants en nombres, dates en dates."""
    resultat, refus = _releve_ou_refus(request)
    return refus or _telechargement(request, resultat, xlsx_du_releve, TYPE_XLSX, "xlsx")


@login_required(login_url="accounts_login")
@require_GET
def releve_reglements_pdf(request):
    """Le même relevé, en PDF : mêmes lignes et mêmes totaux par devise que l'écran, le CSV et le XLSX."""
    resultat, refus = _releve_ou_refus(request)
    return refus or _telechargement(request, resultat, pdf_du_releve, "application/pdf", "pdf")


def _entier(valeur):
    try:
        return int(valeur)
    except (TypeError, ValueError):
        return None


@login_required(login_url="accounts_login")
@require_GET
def tresorerie_previsionnelle(request):
    """Trésorerie de loyers en lecture seule : encaissé, attendu, arriéré (+ recouvrement supposé sous hypothèse), filtrable par période, agence et bien."""
    if not peut(request.user, DONNEES_LIRE):
        return forbidden(request)
    debut, fin, erreur = lire_periode(request.GET)
    hypothese_brute = request.GET.get("hypothese", "").strip() or "0"
    resultat, hypothese = None, Decimal("0")
    try:
        hypothese = Decimal(hypothese_brute.replace(",", "."))
    except InvalidOperation:
        erreur = erreur or "L'hypothèse de recouvrement doit être un pourcentage entre 0 et 100."
    organisation = Organisation.objects.filter(pk=_entier(request.GET.get("agence"))).first() if request.GET.get("agence") else None
    bien = FICHE_BIEN_LOCATIVE_locat.objects.filter(pk=_entier(request.GET.get("bien"))).first() if request.GET.get("bien") else None
    if (request.GET.get("agence") and organisation is None) or (request.GET.get("bien") and bien is None):
        erreur = erreur or "Ce filtre ne correspond à rien dans vos agences."
    if erreur is None:
        try:
            resultat = previsionnel(request.user, debut, fin, timezone.localdate(), bien=bien, organisation=organisation,
                                    hypothese_recouvrement=hypothese)
        except ReglementRefuseError as refus:
            erreur = str(refus)
    agences = Organisation.objects.filter(membres__user=request.user).order_by("nom")
    adhesion = getattr(request.user, "membre", None)
    biens = (FICHE_BIEN_LOCATIVE_locat.objects.filter(organisation=adhesion.organisation).order_by("designation")
             if adhesion is not None else FICHE_BIEN_LOCATIVE_locat.objects.none())
    return render(request, "md_locative/tresorerie_previsionnelle.html", {
        "nav_actif": "tresorerie", "t": resultat, "erreur": erreur, "debut": debut, "fin": fin, "hypothese": hypothese_brute,
        "agences": agences, "biens": biens, "agence_choisie": request.GET.get("agence", ""), "bien_choisi": request.GET.get("bien", "")})
