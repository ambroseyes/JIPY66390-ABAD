"""Applique le niveau d'accès de l'abonnement de l'agence aux écrans métier : lecture seule ou blocage, jamais de suppression de données."""
from django.shortcuts import render
from django.urls import Resolver404, resolve
from django.utils import timezone

from abonnements.models import Abonnement
from abonnements.services import BLOQUE, COMPLET, LECTURE, niveau_d_acces

SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS", "TRACE"})
MODULES_CONCERNES = ("md_", "annonces", "core.")
MODULES_EXEMPTES = ("core.health",)


def _vue_metier(request):
    try:
        module = resolve(request.path_info).func.__module__
    except Resolver404:
        return False
    return module.startswith(MODULES_CONCERNES) and not module.startswith(MODULES_EXEMPTES)


class AbonnementMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if user is None or not user.is_authenticated or not _vue_metier(request):
            return self.get_response(request)
        abonnement = Abonnement.objects.filter(organisation__membres__user=user).first()      # une requête, aucune sans abonnement géré
        niveau = niveau_d_acces(abonnement, timezone.localdate())
        if niveau == COMPLET or (niveau == LECTURE and request.method in SAFE_METHODS):
            return self.get_response(request)
        message = ("Votre abonnement est résilié : l'accès est fermé. Contactez l'exploitant pour le réactiver." if niveau == BLOQUE
                   else "Votre abonnement est en lecture seule (essai terminé ou suspension) : modifier des données est impossible.")
        return render(request, "402.html", {"message": message}, status=402)
