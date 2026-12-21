"""Écrans en lecture seule du journal des règlements : relevé sur une période et rapprochement avec les cumuls (D-FIN-6)."""
import logging

from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, HttpResponseBadRequest
from django.shortcuts import render
from django.views.decorators.http import require_GET
from openpyxl.utils.exceptions import IllegalCharacterError

from core.autorisation import peut
from core.catalogue import DONNEES_LIRE
from core.http import forbidden
from core.periode import lire_periode
from md_locative.export_releve import csv_du_releve, xlsx_du_releve
from md_locative.reglements import ReglementRefuseError, rapprocher, releve

journal = logging.getLogger(__name__)
TYPE_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
MESSAGE_EXPORT_IMPOSSIBLE = "Ce relevé ne peut pas être exporté dans ce format : une valeur enregistrée n'y est pas écrivable. Rien n'a été modifié ; contactez le support."


@login_required(login_url="accounts_login")
@require_GET
def releve_reglements(request):
    if not peut(request.user, DONNEES_LIRE):
        return forbidden(request)
    debut, fin, erreur = lire_periode(request.GET)
    resultat = None
    if erreur is None:
        try:
            resultat = releve(request.user, debut, fin)
        except ReglementRefuseError as refus:
            erreur = str(refus)
    return render(request, "md_locative/releve_reglements.html", {"releve": resultat, "debut": debut, "fin": fin, "erreur": erreur})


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
    if erreur is not None:
        return None, HttpResponseBadRequest(erreur, content_type="text/plain; charset=utf-8")
    try:
        return releve(request.user, debut, fin), None
    except ReglementRefuseError as refus:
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
