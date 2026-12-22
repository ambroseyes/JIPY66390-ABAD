"""Écrans de l'entrée d'un locataire (INV-07). Aucune règle ici : `md_locative.entree`."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from core.http import forbidden
from core.machine import TransitionRefusee
from md_locative import entree as orchestration
from md_locative.forms_entree import EntreeBailForm

LOGIN = "accounts_login"


@login_required(login_url=LOGIN)
@require_http_methods(["GET", "POST"])
def ajouter_entree(request):
    formulaire = EntreeBailForm(request.POST or None, user=request.user)
    if request.method == "POST" and not orchestration.peut_ecrire(request.user):
        return forbidden(request)
    if request.method == "POST" and formulaire.is_valid():
        donnees = formulaire.donnees_du_bail()
        try:
            resume = orchestration.ouvrir(request.user, cle=formulaire.cleaned_data["cle"] or formulaire.fields["cle"].initial,
                                          locataire_pk=donnees["locataire"].pk, donnees=orchestration.serialiser(donnees))
        except orchestration.EntreeIntrouvable:
            raise Http404 from None
        messages.success(request, "Entrée terminée." if resume.terminee else "Entrée ouverte : certaines étapes restent à faire ou à reprendre.")
        return redirect("detail_entree", pk=resume.entree.pk)
    return render(request, "md_locative/entree_form.html", {"nav_actif": "baux", "form": formulaire})


def _entree_ou_404(request, pk):
    try:
        return orchestration._entree_de_l_agence(request.user, pk)
    except orchestration.EntreeIntrouvable:
        raise Http404 from None


@login_required(login_url=LOGIN)
@require_GET
def detail_entree(request, pk):
    entree = _entree_ou_404(request, pk)
    return render(request, "md_locative/entree_detail.html", {"nav_actif": "baux", "entree": entree, "etapes": orchestration.etapes_de(entree)})


@login_required(login_url=LOGIN)
@require_POST
def reprendre_entree(request, pk):
    entree = _entree_ou_404(request, pk)
    if not orchestration.peut_ecrire(request.user):
        return forbidden(request)
    action = request.POST.get("action")
    try:
        if action == "abandonner":
            orchestration.abandonner(request.user, entree.pk)
            messages.info(request, "Entrée abandonnée : le bail déjà créé, s'il existe, est conservé.")
        else:
            resume = orchestration.avancer(request.user, entree.pk)
            messages.success(request, "Entrée terminée." if resume.terminee else "Reprise effectuée : voir l'état de chaque étape.")
    except TransitionRefusee as refus:
        messages.error(request, str(refus))
    return redirect("detail_entree", pk=entree.pk)
