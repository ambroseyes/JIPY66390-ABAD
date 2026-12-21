"""Écran en lecture seule « Pourquoi ce solde a-t-il changé ? » : l'explication calculée par `md_locative.solde`, sans aucune règle dans la vue."""
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_GET

from core.autorisation import peut
from core.catalogue import DONNEES_ECRIRE, DONNEES_LIRE
from core.http import forbidden
from md_locative.questions import INTENTIONS, repondre
from md_locative.reglements import ReglementRefuseError
from md_locative.solde import explication_solde


@login_required(login_url="accounts_login")
@require_GET
def solde_loyer(request, pk):
    if not peut(request.user, DONNEES_LIRE):
        return forbidden(request)
    try:
        explication = explication_solde(request.user, pk, timezone.localdate())
    except ReglementRefuseError:
        raise Http404 from None
    return render(request, "md_locative/solde_loyer.html", {"nav_actif": "baux", "explication": explication,
                                                            "peut_ecrire": peut(request.user, DONNEES_ECRIRE)})


@login_required(login_url="accounts_login")
@require_GET
def questions_loyers(request):
    """Interrogation guidée en français : la réponse est calculée par `md_locative.questions`, la vue ne contient aucune règle."""
    if not peut(request.user, DONNEES_LIRE):
        return forbidden(request)
    question = request.GET.get("q", "").strip()
    reponse = repondre(request.user, question, timezone.localdate()) if question else None
    return render(request, "md_locative/questions_loyers.html", {"nav_actif": "baux", "question": question, "reponse": reponse, "intentions": INTENTIONS})
