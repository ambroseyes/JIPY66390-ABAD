"""Nouvelle version des CGU : page d'acceptation et page de refus (voir core/reacceptation.py).

Placées dans `accounts` : un membre en lecture seule doit pouvoir accepter, et la page doit rester ouverte à qui n'a pas encore accepté. Le serveur
relit tout (version applicable, empreinte) dans le service d'acceptation ; rien n'est enregistré pour un refus.
"""
import logging

from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods

from core import reacceptation
from core.acceptations import AcceptationRefusee, enregistrer_acceptation
from core.models import AcceptationJuridique
from core.texte_juridique import vers_blocs

logger = logging.getLogger(__name__)
MESSAGE_CASE = "Pour continuer, cochez la case : vous acceptez la nouvelle version des conditions générales d'utilisation."
MESSAGE_CHANGEES = "Les conditions ont changé depuis l'affichage de cette page. Relisez la version à jour ci-dessous."


def _suite(request) -> str:
    cible = request.POST.get("suite") or request.GET.get("suite") or ""
    return cible if cible.startswith("/") and url_has_allowed_host_and_scheme(cible, {request.get_host()}, request.is_secure()) else "/"


def _page(request, document, erreur="", statut=200):
    return render(request, "accounts/reacceptation_cgu.html", {
        "document": document, "blocs": vers_blocs(document.contenu), "suite": _suite(request), "erreur": erreur}, status=statut)


@login_required
@require_http_methods(["GET", "POST"])
def accepter(request):
    document = reacceptation.exigence(request.user)
    if document is None:
        reacceptation.verifier(request)
        return redirect(_suite(request))
    if request.method == "GET":
        return _page(request, document)
    if request.POST.get("accepte_cgu") != "on":
        return _page(request, document, MESSAGE_CASE, 400)
    try:
        enregistrer_acceptation(request.user, int(request.POST.get("version_cgu", "")), request.POST.get("empreinte_cgu", ""),
                                AcceptationJuridique.UPDATE)
    except (AcceptationRefusee, ValueError):
        return _page(request, document, MESSAGE_CHANGEES, 409)
    reacceptation.verifier(request)
    return redirect(_suite(request))


@login_required
@require_http_methods(["GET", "POST"])
def refuser(request):
    if request.method == "POST":
        logger.info("refus de la nouvelle version des CGU par l'utilisateur %s (aucune preuve écrite, compte inchangé)", request.user.pk)
        logout(request)
        return redirect("accounts_login")
    return render(request, "accounts/reacceptation_cgu_refus.html", {"document": reacceptation.exigence(request.user)})
