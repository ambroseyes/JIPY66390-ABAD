"""Contrôle central des rôles de l'agence (R2.3, décision D2).

Règle unique, appliquée avant la vue : sur les modules métier (`md_*`, `annonces`), une requête qui
modifie des données (autre chose que GET, HEAD, OPTIONS, TRACE) est refusée (403) si l'utilisateur est en
lecture seule ou n'appartient à aucune agence. Collaborateur et gérant peuvent créer et modifier.
Décision D9 : la suppression (toute route dont le nom contient « supprim », quelle que soit la méthode,
page de confirmation comprise) est réservée au gérant. Un test impose ce nom à toute route qui supprime.

Ce n'est pas un filtre de périmètre : le périmètre reste explicite dans chaque requête
(`core.scope`). Les vues `accounts` (connexion, déconnexion, mon compte) ne sont pas concernées.
"""
import logging

from django.urls import Resolver404, resolve

from audit.models import Action, Resultat
from audit.services import record
from core.autorisation import peut
from core.catalogue import DONNEES_ECRIRE, DONNEES_SUPPRIMER
from core.http import forbidden

logger = logging.getLogger("core.roles")

SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS", "TRACE"})
BUSINESS_MODULE_PREFIXES = ("md_", "annonces", "core.")


DELETION_ROUTE_MARKER = "supprim"


def _business_match(request):
    """La résolution de la route si c'est une vue métier, sinon None."""
    try:
        match = resolve(request.path_info)
    except Resolver404:
        return None
    return match if match.func.__module__.startswith(BUSINESS_MODULE_PREFIXES) else None


def _refusal(request, user, reason, motif, route):
    logger.info("accès refusé (%s) user=%s %s %s", motif, user.pk, request.method, request.path)
    record(Action.REFUS_ACCES, request=request, user=user, resultat=Resultat.REFUS,
           details={"route": route or "", "methode": request.method, "motif": motif})
    return forbidden(request, reason)


class RolesMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if user is None or not user.is_authenticated:
            return self.get_response(request)
        match = _business_match(request)
        if match is None:
            return self.get_response(request)
        if DELETION_ROUTE_MARKER in (match.url_name or "") and not peut(user, DONNEES_SUPPRIMER):
            return _refusal(request, user, "Seul le gérant de l'agence peut supprimer des données.",
                            "suppression_reservee_au_gerant", match.url_name)
        if request.method not in SAFE_METHODS and not peut(user, DONNEES_ECRIRE):
            return _refusal(request, user, "Votre rôle (lecture seule) ne permet pas de modifier les données de l'agence.",
                            "lecture_seule", match.url_name)
        return self.get_response(request)
