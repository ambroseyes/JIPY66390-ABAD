from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse

from profils.completude import FONCTIONNALITES, exiger, progression
from profils.forms import CHAMPS_INFORMATIONS, CHAMPS_PROFESSIONNELS, FormulaireProfil
from profils.redirections import adresse_sure
from profils.sections import sections_du_compte

LOGIN = "accounts_login"


def _contexte(request, form, section: str, titre: str, **extra) -> dict:
    return {"form": form, "titre": titre, "sections": sections_du_compte(request.user, section), "progression": progression(request.user),
            "nav_actif": "compte", "peut_ecrire": True, **extra}   # son propre profil : l'écriture ne dépend pas des droits d'agence


def _page_de_section(request, champs, section: str, titre: str, nom_route: str):
    if request.method == "POST":
        form = FormulaireProfil(request.user, champs, request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Vos informations sont enregistrées.")
            return redirect(nom_route)
    else:
        form = FormulaireProfil(request.user, champs)
    return render(request, "profils/section.html", _contexte(request, form, section, titre, retour_url=reverse("accounts_mon_compte")))


@login_required(login_url=LOGIN)
def informations_personnelles(request):
    return _page_de_section(request, CHAMPS_INFORMATIONS, "informations_personnelles", "Informations personnelles", "profils_informations")


@login_required(login_url=LOGIN)
def profil_professionnel(request):
    return _page_de_section(request, CHAMPS_PROFESSIONNELS, "profil_professionnel", "Profil professionnel", "profils_professionnel")


@login_required(login_url=LOGIN)
def completer(request):
    """Formulaire contextuel : seulement les champs que la fonctionnalité demandée exige et que le compte n'a pas encore ; puis retour à l'opération."""
    code = request.GET.get("fonctionnalite", "")
    if code not in FONCTIONNALITES:
        raise Http404("Fonctionnalité inconnue")
    suite = adresse_sure(request, request.GET.get("next"))
    manquants = exiger(request.user, code)
    if not manquants:
        return redirect(suite)
    noms = [champ.nom for champ in manquants]
    if request.method == "POST":
        form = FormulaireProfil(request.user, noms, request.POST, obligatoires=True)
        if form.is_valid():
            form.save()
            return redirect(suite)
    else:
        form = FormulaireProfil(request.user, noms, obligatoires=True)
    return render(request, "profils/completer.html", {
        "form": form, "fonctionnalite": FONCTIONNALITES[code], "retour_url": suite, "nav_actif": "compte", "peut_ecrire": True})
