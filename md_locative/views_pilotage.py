"""Écrans de pilotage en lecture seule : variation de rentabilité entre deux périodes (INV-02)."""
from datetime import date

from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.views.decorators.http import require_GET

from core.autorisation import peut
from core.catalogue import DONNEES_LIRE
from core.http import forbidden
from core.periode import lire_periode
from md_locative.rentabilite import AnalyseRefuseeError, comparer

MESSAGE_PERIODE_AVANT = "La période de référence est invalide : saisissez des dates au format AAAA-MM-JJ, le début avant la fin."


def _decaler_d_un_an(jour: date) -> date:
    try:
        return jour.replace(year=jour.year - 1)
    except ValueError:      # 29 février
        return jour.replace(year=jour.year - 1, day=28)


def _periode_de_reference(parametres, apres):
    """`(début, fin, erreur)` : la période de référence saisie, sinon la même période un an plus tôt."""
    brut_debut, brut_fin = parametres.get("avant_debut"), parametres.get("avant_fin")
    if not brut_debut and not brut_fin:
        return _decaler_d_un_an(apres[0]), _decaler_d_un_an(apres[1]), None
    try:
        debut, fin = date.fromisoformat(brut_debut or ""), date.fromisoformat(brut_fin or "")
    except ValueError:
        return *(_decaler_d_un_an(j) for j in apres), MESSAGE_PERIODE_AVANT
    if debut > fin:
        return *(_decaler_d_un_an(j) for j in apres), MESSAGE_PERIODE_AVANT
    return debut, fin, None


@login_required(login_url="accounts_login")
@require_GET
def variation_rentabilite(request):
    """Pourquoi le taux d'encaissement a-t-il varié ? Formule, périmètre, sources et pont en euros ; période invalide ou panne : message lisible."""
    if not peut(request.user, DONNEES_LIRE):
        return forbidden(request)
    debut, fin, erreur = lire_periode(request.GET)
    avant_debut, avant_fin, erreur_avant = _periode_de_reference(request.GET, (debut, fin))
    erreur = erreur or erreur_avant
    resultat = None
    if erreur is None:
        try:
            resultat = comparer(request.user, (avant_debut, avant_fin), (debut, fin))
        except AnalyseRefuseeError as refus:
            erreur = str(refus)
    adhesion = getattr(request.user, "membre", None)
    return render(request, "md_locative/variation_rentabilite.html", {
        "nav_actif": "rentabilite", "v": resultat, "erreur": erreur, "debut": debut, "fin": fin,
        "avant_debut": avant_debut, "avant_fin": avant_fin, "agence": adhesion.organisation if adhesion is not None else None})
