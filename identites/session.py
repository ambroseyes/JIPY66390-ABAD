"""Ouverture de la session après une authentification fédérée : mêmes effets que la connexion par mot de passe (agence active remise à zéro, audit)."""
from django.contrib.auth import login
from django.shortcuts import redirect
from django.urls import reverse

from accounts import retour_connexion
from audit.models import Action
from audit.services import record
from core.agence_active import CLE_SESSION_AGENCE
from core.models import Membre

BACKEND = "django.contrib.auth.backends.ModelBackend"


def ouvrir(request, user, fournisseur: str):
    login(request, user, backend=BACKEND)
    request.session.pop(CLE_SESSION_AGENCE, None)       # le choix d'agence d'une session précédente n'est jamais repris
    record(Action.CONNEXION, request=request, user=user, details={"methode": fournisseur})
    if Membre.objects.filter(user=user).count() > 1:
        return redirect("mes_agences")
    return redirect(retour_connexion.destination(request, reverse("index_annones")))
