"""Session d'administration : expiration à 15 minutes d'inactivité et passage obligé par le second facteur.

La protection des vues elle-même (AdminSite.has_permission) ne dépend pas de ce middleware ni de l'URL de l'administration ; ici on
s'occupe de l'expérience (redirection vers l'enrôlement ou la vérification) et de l'inactivité propre à l'administration.
"""
import time

from django.conf import settings
from django.contrib.auth import logout
from django.http import HttpResponseRedirect
from django.urls import NoReverseMatch, reverse
from django.utils.http import urlencode

from securite import mfa
from securite.journal import Action, Resultat, consigner
from src.middleware_inactivite import CLE_ACTIVITE

PAS_ECRITURE_SECONDES = 60        # la session n'est réécrite qu'une fois par minute
VUES_LIBRES = ("login", "logout", "jsi18n")


def _prefixe_administration() -> str:
    try:
        return reverse("admin:index")
    except NoReverseMatch:
        return "/admin/"


def _est_page_d_administration(request) -> bool:
    chemin = request.path_info
    prefixe = _prefixe_administration()
    if not chemin.startswith(prefixe):
        return False
    reste = chemin[len(prefixe):].strip("/")
    return reste not in VUES_LIBRES


class AdministrationSecuriseeMiddleware:
    """Pour un compte privilégié : horodatage de dernière activité du SITE (clé partagée avec l'inactivité de session), expiration au-delà du
    seuil, et passage obligé par le second facteur sur les pages d'administration."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if mfa.est_privilegie(request.user):
            reponse = self._appliquer(request)
            if reponse is not None:
                return reponse
        return self.get_response(request)

    def _appliquer(self, request):
        if self._inactif_depuis_trop_longtemps(request):
            consigner(Action.SESSION_ADMIN_EXPIREE, request=request, resultat=Resultat.REFUS)
            logout(request)
            return HttpResponseRedirect(f"{reverse('admin:login')}?{urlencode({'next': request.get_full_path()})}")
        self._horodater(request)
        if not _est_page_d_administration(request):
            return None
        if not getattr(settings, "SECURITE_MFA_ADMIN_OBLIGATOIRE", False) or mfa.est_verifie(request):
            return None
        cible = "securite:mfa_verifier" if mfa.a_mfa(request.user) else "securite:mfa_enroler"
        return HttpResponseRedirect(f"{reverse(cible)}?{urlencode({'next': request.get_full_path()})}")

    @staticmethod
    def _inactif_depuis_trop_longtemps(request) -> bool:
        derniere = request.session.get(CLE_ACTIVITE)
        return isinstance(derniere, (int, float)) and time.time() - derniere > settings.SESSION_INACTIVITE_ADMIN_SECONDES

    @staticmethod
    def _horodater(request) -> None:
        derniere = request.session.get(CLE_ACTIVITE)
        if not isinstance(derniere, (int, float)) or time.time() - derniere >= PAS_ECRITURE_SECONDES:
            request.session[CLE_ACTIVITE] = time.time()
