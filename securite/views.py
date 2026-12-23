"""Enrôlement et vérification du second facteur, ré-authentification, codes de secours. Pages sans cache, protégées par la session."""
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseRedirect
from django.shortcuts import render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods

from audit.models import Action, Resultat
from identites import reauth
from securite import limitation, mfa, totp
from securite.forms import CodeForm, MotDePasseForm
from securite.journal import consigner

EMETTEUR = "XXL-Lockimmo"
NOM_LIMITE_REAUTH = "reauth"


def _destination(request, defaut: str) -> str:
    cible = request.POST.get("next") or request.GET.get("next") or ""
    sure = url_has_allowed_host_and_scheme(cible, allowed_hosts={request.get_host()}, require_https=request.is_secure())
    return cible if sure else defaut


def _page(request, modele, contexte, statut=200):
    reponse = render(request, f"securite/{modele}.html", {"next": _destination(request, ""), **contexte}, status=statut)
    reponse["Cache-Control"] = "no-store, private"
    return reponse


@sensitive_post_parameters("code", "mot_de_passe")
@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def enroler(request):
    try:
        secret = mfa.demarrer_enrolement(request.user)
    except mfa.EnrolementImpossibleError:
        return HttpResponseRedirect(reverse("securite:mfa_verifier"))
    formulaire = CodeForm(request.POST or None)
    if request.method == "POST" and formulaire.is_valid():
        codes = mfa.confirmer_enrolement(request.user, formulaire.cleaned_data["code"], request=request)
        if codes is not None:
            mfa.marquer_verifie(request)
            reauth.marquer(request)
            return _page(request, "codes_secours", {"codes": codes, "suite": _destination(request, reverse("admin:index"))})
        formulaire.add_error("code", "Code invalide ou compte temporairement verrouillé.")
    uri = totp.uri_de_provisionnement(secret, request.user.get_username(), EMETTEUR)
    return _page(request, "enroler", {"formulaire": formulaire, "secret": secret, "uri": uri}, 400 if formulaire.errors else 200)


@sensitive_post_parameters("code", "mot_de_passe")
@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def verifier(request):
    if not mfa.a_mfa(request.user):
        return HttpResponseRedirect(reverse("securite:mfa_enroler"))
    formulaire = CodeForm(request.POST or None)
    if request.method == "POST" and formulaire.is_valid():
        if mfa.verifier(request.user, formulaire.cleaned_data["code"], request=request):
            request.session.cycle_key()
            mfa.marquer_verifie(request)
            reauth.marquer(request)
            return HttpResponseRedirect(_destination(request, reverse("admin:index")))
        formulaire.add_error("code", "Code invalide ou compte temporairement verrouillé.")
    return _page(request, "verifier", {"formulaire": formulaire}, 400 if formulaire.errors else 200)


@sensitive_post_parameters("code", "mot_de_passe")
@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def reauthentifier(request):
    formulaire = MotDePasseForm(request.POST or None)
    if request.method == "POST" and formulaire.is_valid():
        if not limitation.reserver(NOM_LIMITE_REAUTH, request.user.pk):
            consigner(Action.REAUTHENTIFICATION, request=request, resultat=Resultat.REFUS, details={"motif": "verrouille"})
        elif request.user.check_password(formulaire.cleaned_data["mot_de_passe"]):
            limitation.oublier(NOM_LIMITE_REAUTH, request.user.pk)
            reauth.marquer(request)
            consigner(Action.REAUTHENTIFICATION, request=request)
            return HttpResponseRedirect(_destination(request, reverse("admin:index")))
        else:
            consigner(Action.REAUTHENTIFICATION, request=request, resultat=Resultat.ECHEC)
        formulaire.add_error("mot_de_passe", "Mot de passe incorrect ou compte temporairement verrouillé.")
    return _page(request, "reauth", {"formulaire": formulaire}, 400 if formulaire.errors else 200)


@sensitive_post_parameters("code", "mot_de_passe")
@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def regenerer_codes(request):
    if not mfa.a_mfa(request.user) or not mfa.est_verifie(request):
        return HttpResponseRedirect(reverse("securite:mfa_verifier"))
    if not reauth.est_recente(request):
        return HttpResponseRedirect(f"{reverse('securite:reauthentifier')}?next={reverse('securite:codes_secours')}")
    if request.method == "POST":
        codes = mfa.regenerer_codes_secours(request.user, request=request)
        return _page(request, "codes_secours", {"codes": codes, "suite": reverse("admin:index")})
    return _page(request, "regenerer", {})
