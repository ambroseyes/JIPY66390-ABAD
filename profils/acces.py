"""`profil_requis("fonctionnalite")` : la vue n'est exécutée que si le profil suffit à CETTE opération ; sinon, formulaire contextuel puis retour."""
from functools import wraps
from urllib.parse import urlencode

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import ImproperlyConfigured
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse

from profils.completude import FONCTIONNALITES, exiger


def verifier_fonctionnalite(code: str) -> str:
    if code not in FONCTIONNALITES:
        raise ImproperlyConfigured(f"profil_requis : fonctionnalité inconnue {code!r} (connues : {sorted(FONCTIONNALITES)})")
    return code


def rediriger_si_incomplet(request: HttpRequest, code: str) -> HttpResponse | None:
    """Réponse de redirection (connexion, ou formulaire contextuel avec retour `next`) ; `None` quand l'opération peut avoir lieu."""
    if not request.user.is_authenticated:
        return redirect_to_login(request.get_full_path(), reverse("accounts_login"))
    if not exiger(request.user, code):
        return None
    parametres = urlencode({"fonctionnalite": code, "next": request.get_full_path()})
    return redirect(f"{reverse('profils_completer')}?{parametres}")


def profil_requis(fonctionnalite: str):
    code = verifier_fonctionnalite(fonctionnalite)

    def decorateur(vue):
        @wraps(vue)
        def enveloppe(request, *args, **kwargs):
            return rediriger_si_incomplet(request, code) or vue(request, *args, **kwargs)
        return enveloppe
    return decorateur


class ProfilRequisMixin:
    """À placer avant `View` : `fonctionnalite_requise = "souscrire_offre"`."""
    fonctionnalite_requise: str = ""

    def dispatch(self, request, *args, **kwargs):
        reponse = rediriger_si_incomplet(request, verifier_fonctionnalite(self.fonctionnalite_requise))
        return reponse or super().dispatch(request, *args, **kwargs)
