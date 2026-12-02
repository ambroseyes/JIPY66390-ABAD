"""Écrans en lecture seule du journal des règlements : relevé sur une période et rapprochement avec les cumuls (D-FIN-6)."""
from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.views.decorators.http import require_GET

from core.autorisation import peut
from core.catalogue import DONNEES_LIRE
from core.http import forbidden
from core.periode import lire_periode
from core.scope import utilisateurs_du_perimetre
from md_locative.reglements import ReglementRefuseError, rapprocher, releve


@login_required(login_url="accounts_login")
@require_GET
def releve_reglements(request):
    if not peut(request.user, DONNEES_LIRE):
        return forbidden(request)
    debut, fin, erreur = lire_periode(request.GET)
    resultat = None
    if erreur is None:
        try:
            resultat = releve(utilisateurs_du_perimetre(request.user), debut, fin)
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
        ecarts = rapprocher(utilisateurs_du_perimetre(request.user))
    except ReglementRefuseError as refus:
        erreur = str(refus)
    return render(request, "md_locative/rapprochement_reglements.html", {"ecarts": ecarts, "erreur": erreur})
