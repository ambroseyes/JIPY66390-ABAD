"""Limitation des essais sur la connexion de l'administration, avec le même compteur que la connexion de l'application.

Sans elle, `/admin/login/` accepterait des essais illimités et contournerait les cinq essais par quinze minutes.
"""
import functools

from django.http import HttpResponse
from django.views.decorators.cache import never_cache

from accounts.utility import login_throttle
from audit.models import Action, Resultat
from audit.services import record

MESSAGE_TROP_D_ESSAIS = "Trop de tentatives. Réessayez dans quelques minutes."
REDIRECTIONS = (301, 302)


def proteger_connexion_admin(site):
    """Enveloppe `site.login` (appelé une fois, avant la construction des routes de l'administration)."""
    if getattr(site, "_connexion_limitee", False):
        return
    login_original = site.login

    @never_cache
    @functools.wraps(login_original)
    def login_limite(request, extra_context=None):
        if request.method != "POST":
            return login_original(request, extra_context)
        identifiant = request.POST.get("username", "")
        if login_throttle.is_locked(request, identifiant):
            record(Action.CONNEXION_BLOQUEE, request=request, resultat=Resultat.REFUS)
            return HttpResponse(MESSAGE_TROP_D_ESSAIS, status=429, content_type="text/plain; charset=utf-8")
        reponse = login_original(request, extra_context)
        if reponse.status_code in REDIRECTIONS:
            login_throttle.reset(request, identifiant)
        elif reponse.status_code == 200:  # le formulaire est réaffiché avec son erreur : échec
            login_throttle.record_failure(request, identifiant)
        return reponse

    site.login = login_limite
    site._connexion_limitee = True
