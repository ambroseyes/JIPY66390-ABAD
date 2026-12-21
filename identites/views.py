"""Routes de fédération : connexion, retour du fournisseur, inscription (CGU), méthodes liées, liaison, déliaison, vérification."""
import json
import os
from types import SimpleNamespace

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse, HttpResponseNotAllowed
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import urlencode
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from accounts.acceptation_cgu import MESSAGE_CASE, lire_acceptation, reponse_inscription_fermee
from accounts.utility import login_throttle
from core.acceptations import AcceptationRefusee
from core.models import DocumentJuridique
from identites import comptes, flux, liaison, parcours, reauth, session
from identites import type_compte as types
from identites.limitation import LIMITE_ENTREE, LIMITE_RETOUR, limiter
from identites.erreurs import ErreurFederation
from identites.fournisseurs import registre
from identites.journal import consigner
from identites.models import IdentiteExterne, Intention, Resultat, TypeEvenement
from identites.profil import profil_depuis_retour

MESSAGE_CGU_CHANGEES = ("Les conditions générales d'utilisation ont changé depuis l'affichage de cette page. "
                        "Relisez la version à jour ci-dessous et acceptez-la pour continuer.")


def _fournisseur(code):
    fournisseur = registre.obtenir(code)
    if fournisseur is None:
        raise Http404("fournisseur inconnu ou non configuré")
    return fournisseur


def _redirect_uri(request) -> str:
    chemin = reverse("identites_retour", args=[request_code(request)])
    base = os.environ.get("IDENTITES_URL_PUBLIQUE", "").strip().rstrip("/")
    return f"{base}{chemin}" if base else request.build_absolute_uri(chemin)


def request_code(request) -> str:
    return request.resolver_match.kwargs["code"]


@require_GET
@limiter("identites-entree", LIMITE_ENTREE)
def connexion(request, code):
    fournisseur = _fournisseur(code)
    types.memoriser(request)
    return redirect(flux.demarrer(request, fournisseur, Intention.CONNEXION, _redirect_uri(request)))


@csrf_exempt  # le POST inter-sites d'Apple (form_post) ne peut pas porter de jeton CSRF : il ne fait que déposer le code, sans effet sur un compte
@limiter("identites-retour", LIMITE_RETOUR)
def retour(request, code):
    fournisseur = _fournisseur(code)
    if request.method == "POST" and fournisseur.response_mode == "form_post":
        return _deposer(request, fournisseur)
    if request.method != "GET":
        return HttpResponseNotAllowed(["GET"] + (["POST"] if fournisseur.response_mode == "form_post" else []))
    donnees = None
    try:
        donnees = flux.consommer(request, request.GET.get("state", ""), fournisseur)
        if request.GET.get("error"):
            raise ErreurFederation("acces_refuse")
        code_recu = request.GET.get("code") or donnees.code_recu
        profil = profil_depuis_retour(fournisseur, donnees, code_recu, _redirect_uri(request))
        return parcours.suivre(request, fournisseur, donnees, profil)
    except ErreurFederation as erreur:
        return _echec(request, fournisseur, erreur, donnees)


def _deposer(request, fournisseur):
    """Apple renvoie un POST sans cookie de session : on garde le code côté serveur et on redirige vers un GET qui, lui, porte la session."""
    etat = request.POST.get("state", "")
    inconnu = {}
    if request.POST.get("user"):
        try:
            inconnu = json.loads(request.POST["user"])
        except ValueError:
            inconnu = {}
    flux.deposer_retour(etat, request.POST.get("code", ""), inconnu if isinstance(inconnu, dict) else {})
    parametres = {"state": etat}
    if request.POST.get("error"):
        parametres["error"] = request.POST["error"][:64]
    reponse = HttpResponse(status=303)          # 303 : le navigateur repasse en GET, avec son cookie de session
    reponse["Location"] = f"{reverse('identites_retour', args=[fournisseur.code])}?{urlencode(parametres)}"
    return reponse


def _echec(request, fournisseur, erreur: ErreurFederation, donnees):
    if erreur.code == "rejeu":
        consigner(TypeEvenement.REJEU_REFUSE, Resultat.REFUS, request=request, fournisseur=fournisseur.code, code=erreur.code)
    else:
        consigner(TypeEvenement.ECHEC, Resultat.ECHEC, request=request, fournisseur=fournisseur.code, user=_user(donnees) if donnees else None,
                  code=erreur.code)
    messages.error(request, erreur.message)
    sensible = donnees is not None and donnees.intention != Intention.CONNEXION
    return redirect("identites_methodes" if sensible else "accounts_login")


def _user(donnees):
    return SimpleNamespace(pk=donnees.user_id) if donnees.user_id else None


# --- inscription ---------------------------------------------------------------------------------------------------

@limiter("identites-inscription", LIMITE_ENTREE)
def inscription(request):
    attente = parcours.inscription_en_attente(request)
    if attente is None:
        messages.error(request, ErreurFederation.MESSAGES["etat_invalide"])
        return redirect("accounts_login")
    cgu = DocumentJuridique.en_vigueur("cgu")
    if cgu is None or not comptes.inscription_ouverte():
        return reponse_inscription_fermee(request)
    contexte = {"cgu": cgu, "profil": {k: v for k, v in attente.inscription.items() if k != parcours.CLE_TYPE},
               "type_compte": types.libelle(types.normaliser(attente.inscription.get(parcours.CLE_TYPE))), "fournisseur": registre.connu(attente.fournisseur)}
    if request.method != "POST":
        return render(request, "identites/inscription.html", contexte)
    acceptation, message = lire_acceptation(request.POST)
    if acceptation is None:
        statut = 200 if message == MESSAGE_CASE else 409
        contexte["erreur"] = message
        return render(request, "identites/inscription.html", contexte, status=statut)
    try:
        user, profil = parcours.consommer_inscription(request, attente, acceptation)
    except AcceptationRefusee:
        contexte["erreur"] = MESSAGE_CGU_CHANGEES
        return render(request, "identites/inscription.html", contexte, status=409)
    except ErreurFederation as erreur:
        messages.error(request, erreur.message)
        return redirect("accounts_login")
    return session.ouvrir(request, user, profil.fournisseur)


# --- méthodes de connexion (compte connecté) ---------------------------------------------------------------------

@login_required(login_url="accounts_login")
def methodes(request):
    liees = {i.fournisseur: i for i in IdentiteExterne.objects.filter(user=request.user)}
    lignes = [{"fournisseur": f, "identite": liees.get(f.code)} for f in registre.tous() if f.est_configure() or f.code in liees]
    return render(request, "identites/methodes.html", {
        "lignes": lignes, "mot_de_passe": request.user.has_usable_password(), "recente": reauth.est_recente(request),
        "nav_actif": "compte"})


@login_required(login_url="accounts_login")
@require_POST
@limiter("identites-entree", LIMITE_ENTREE)
def lier(request, code):
    fournisseur = _fournisseur(code)
    if not reauth.est_recente(request):
        messages.error(request, liaison.REFUS["reauth_requise"])
        return redirect("identites_reauth")
    return redirect(flux.demarrer(request, fournisseur, Intention.LIAISON, _redirect_uri(request), user=request.user))


@login_required(login_url="accounts_login")
@require_POST
@limiter("identites-entree", LIMITE_ENTREE)
def verifier(request, code):
    fournisseur = _fournisseur(code)
    if not IdentiteExterne.objects.filter(user=request.user, fournisseur=fournisseur.code).exists():
        return liaison._refuser(request, TypeEvenement.REAUTH, fournisseur, request.user, "inconnue")
    return redirect(flux.demarrer(request, fournisseur, Intention.REAUTH, _redirect_uri(request), user=request.user))


@login_required(login_url="accounts_login")
@require_POST
def delier(request, code):
    fournisseur = registre.connu(code)
    if fournisseur is None:
        raise Http404("fournisseur inconnu")
    return liaison.delier(request, request.user, fournisseur)


@login_required(login_url="accounts_login")
def reauth_page(request):
    """Confirmation que c'est bien le titulaire : mot de passe (s'il en a un) ou une méthode déjà liée."""
    erreur = ""
    if request.method == "POST":
        cle = request.user.get_username()
        if login_throttle.is_locked(request, cle):
            consigner(TypeEvenement.REAUTH, Resultat.REFUS, request=request, user=request.user, code="trop_de_tentatives")
            return render(request, "identites/verifier.html", _contexte_reauth(request, "Trop de tentatives. Réessayez dans quelques minutes."), status=429)
        if request.user.has_usable_password() and request.user.check_password(request.POST.get("password", "")):
            login_throttle.reset(request, cle)
            reauth.marquer(request)
            consigner(TypeEvenement.REAUTH, Resultat.SUCCES, request=request, fournisseur="mot_de_passe", user=request.user)
            return redirect("identites_methodes")
        login_throttle.record_failure(request, cle)
        consigner(TypeEvenement.REAUTH, Resultat.ECHEC, request=request, fournisseur="mot_de_passe", user=request.user, code="mot_de_passe")
        erreur = "Mot de passe incorrect."
    return render(request, "identites/verifier.html", _contexte_reauth(request, erreur), status=200)


def _contexte_reauth(request, erreur):
    liees = set(IdentiteExterne.objects.filter(user=request.user).values_list("fournisseur", flat=True))
    return {"erreur": erreur, "mot_de_passe": request.user.has_usable_password(),
            "fournisseurs": [f for f in registre.disponibles() if f.code in liees], "nav_actif": "compte"}
