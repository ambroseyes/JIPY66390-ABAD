"""Contrôle central des rôles de l'agence (R2.3, décision D2).

Règle unique, appliquée avant la vue : sur les modules métier (`md_*`, `annonces`), une requête qui
modifie des données (autre chose que GET, HEAD, OPTIONS, TRACE) est refusée (403) si l'utilisateur est en
lecture seule ou n'appartient à aucune agence. Collaborateur et gérant peuvent écrire ; aucune action
réservée au gérant n'existe encore (gestion des membres : à venir).

Ce n'est pas un filtre de périmètre : le périmètre reste explicite dans chaque requête
(`core.scope`). Les vues `accounts` (connexion, déconnexion, mon compte) ne sont pas concernées.
"""
import logging

from django.http import HttpResponseForbidden
from django.urls import Resolver404, resolve

from core.models import Membre, Role

logger = logging.getLogger("core.roles")

SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS", "TRACE"})
BUSINESS_MODULE_PREFIXES = ("md_", "annonces")
WRITE_ROLES = frozenset({Role.GERANT, Role.COLLABORATEUR})


def _is_business_view(request):
    try:
        match = resolve(request.path_info)
    except Resolver404:
        return False
    return match.func.__module__.startswith(BUSINESS_MODULE_PREFIXES)


def _may_write(user):
    role = Membre.objects.filter(user=user).values_list("role", flat=True).first()
    return role in WRITE_ROLES


class RolesMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if (request.method not in SAFE_METHODS
                and user is not None and user.is_authenticated
                and _is_business_view(request)
                and not _may_write(user)):
            logger.info("écriture refusée (lecture seule) user=%s %s %s", user.pk, request.method, request.path)
            return HttpResponseForbidden(
                "Votre rôle (lecture seule) ne permet pas de modifier les données de l'agence.",
                content_type="text/plain; charset=utf-8",
            )
        return self.get_response(request)
