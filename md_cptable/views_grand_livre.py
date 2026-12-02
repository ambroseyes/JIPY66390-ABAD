"""Écrans en lecture seule du grand livre : balance par compte et détail d'un compte (D-FIN-6). Les chiffres viennent des services."""
import logging

from django.contrib.auth.decorators import login_required
from django.db import DatabaseError
from django.http import Http404
from django.shortcuts import render
from django.views.decorators.http import require_GET

from core.autorisation import peut
from core.catalogue import DONNEES_LIRE
from core.http import forbidden
from core.pannes import MESSAGE_INDISPONIBLE
from core.periode import lire_periode
from core.scope import utilisateurs_du_perimetre
from md_cptable.grand_livre import EcritureRefuseeError, balance, detail_du_compte
from md_cptable.models import FICHE_COMPTE_COMPTABLE


logger = logging.getLogger(__name__)


@login_required(login_url="accounts_login")
@require_GET
def grand_livre(request):
    if not peut(request.user, DONNEES_LIRE):
        return forbidden(request)
    debut, fin, erreur = lire_periode(request.GET)
    resultat = None
    if erreur is None:
        try:
            resultat = balance(utilisateurs_du_perimetre(request.user), debut, fin)
        except EcritureRefuseeError as refus:
            erreur = str(refus)
    return render(request, "md_cptable/pages/grand_livre/balance.html", {"balance": resultat, "debut": debut, "fin": fin, "erreur": erreur})


@login_required(login_url="accounts_login")
@require_GET
def detail_compte(request, compte_id):
    if not peut(request.user, DONNEES_LIRE):
        return forbidden(request)
    perimetre = utilisateurs_du_perimetre(request.user)
    try:
        compte = FICHE_COMPTE_COMPTABLE.objects.filter(pk=compte_id, user__in=perimetre).first()
    except DatabaseError:
        logger.exception("détail de compte : base de données indisponible")
        return render(request, "md_cptable/pages/grand_livre/detail.html",
                      {"compte": None, "lignes": (), "debut": None, "fin": None, "erreur": MESSAGE_INDISPONIBLE}, status=503)
    if compte is None:
        raise Http404
    debut, fin, erreur = lire_periode(request.GET)
    lignes = ()
    if erreur is None:
        try:
            lignes = detail_du_compte(perimetre, compte, debut, fin)
        except EcritureRefuseeError as refus:
            erreur = str(refus)
    return render(request, "md_cptable/pages/grand_livre/detail.html",
                  {"compte": compte, "lignes": lignes, "debut": debut, "fin": fin, "erreur": erreur})
