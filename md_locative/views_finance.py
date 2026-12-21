"""Écrans en lecture seule du journal des règlements : relevé sur une période et rapprochement avec les cumuls (D-FIN-6)."""
import logging

from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, HttpResponseBadRequest
from django.shortcuts import render
from django.views.decorators.http import require_GET

from core.autorisation import peut
from core.catalogue import DONNEES_LIRE
from core.http import forbidden
from core.periode import lire_periode
from md_locative.export_releve import csv_du_releve
from md_locative.reglements import ReglementRefuseError, rapprocher, releve

journal = logging.getLogger(__name__)
MESSAGE_EXPORT_IMPOSSIBLE = "Ce relevé ne peut pas être exporté : une valeur enregistrée n'est pas encodable. Rien n'a été modifié ; contactez le support."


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


@login_required(login_url="accounts_login")
@require_GET
def releve_reglements_csv(request):
    """Le relevé de l'écran, en CSV : mêmes lignes et mêmes totaux (ceux du service `releve`), même périmètre d'agence."""
    if not peut(request.user, DONNEES_LIRE):
        return forbidden(request)
    debut, fin, erreur = lire_periode(request.GET)
    if erreur is not None:
        return HttpResponseBadRequest(erreur, content_type="text/plain; charset=utf-8")
    try:
        resultat = releve(request.user, debut, fin)
    except ReglementRefuseError as refus:
        return HttpResponse(str(refus), status=503, content_type="text/plain; charset=utf-8", headers={"Retry-After": "30"})
    try:
        contenu = csv_du_releve(resultat)
    except UnicodeEncodeError:
        journal.exception("Export CSV du relevé impossible : valeur non encodable en UTF-8 (agence de l'utilisateur %s)", request.user.pk)
        return HttpResponse(MESSAGE_EXPORT_IMPOSSIBLE, status=500, content_type="text/plain; charset=utf-8")
    reponse = HttpResponse(contenu, content_type="text/csv; charset=utf-8")
    reponse["Content-Disposition"] = f'attachment; filename="releve-reglements-{debut.isoformat()}-{fin.isoformat()}.csv"'
    return reponse
