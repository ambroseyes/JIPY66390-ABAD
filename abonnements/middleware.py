"""Applique le niveau d'accès de l'abonnement de l'agence aux écrans métier : lecture seule ou blocage, jamais de suppression de données."""
import logging

from django.db import DatabaseError
from django.http import HttpResponse
from django.shortcuts import render
from django.urls import Resolver404, resolve
from django.utils import timezone

from abonnements.models import Abonnement
from abonnements.services import (
    BLOQUE,
    COMPLET,
    ESSAI_JOURS_PAR_DEFAUT,
    LECTURE,
    impaye_depuis,
    niveau_d_acces,
)
from core.agence_active import agence_active_en_sous_requete
from core.models import Organisation
from core.pannes import MESSAGE_INDISPONIBLE

logger = logging.getLogger(__name__)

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
        try:
            # `is_authenticated` charge l'utilisateur depuis la base (paresseux) : avec les sessions en cache, c'est la première requête qui peut échouer.
            concerne = user is not None and user.is_authenticated and _vue_metier(request)
            abonnement = Abonnement.objects.filter(organisation_id=agence_active_en_sous_requete(user)).first() if concerne else None      # AGENCE ACTIVE seulement (jamais une autre agence du compte)
            # Sans abonnement : l'essai implicite se compte depuis la création de l'agence (une requête de plus, seulement dans ce cas).
            cree_le = (Organisation.objects.filter(pk=agence_active_en_sous_requete(user)).values_list("cree_le", flat=True).first()
                       if concerne and abonnement is None else None)
        except DatabaseError:
            # Refus par défaut : sans réponse de la base on ne sait pas si l'abonnement autorise l'accès, on ne l'ouvre donc pas.
            logger.exception("contrôle d'abonnement : base de données indisponible")
            return HttpResponse(MESSAGE_INDISPONIBLE, status=503, content_type="text/plain; charset=utf-8", headers={"Retry-After": "30"})
        if not concerne:
            return self.get_response(request)       # hors du `try` : une erreur de base levée par la vue garde le comportement du projet
        try:
            depuis = impaye_depuis(abonnement)
        except DatabaseError:
            logger.exception("contrôle d'abonnement : base de données indisponible")
            return HttpResponse(MESSAGE_INDISPONIBLE, status=503, content_type="text/plain; charset=utf-8", headers={"Retry-After": "30"})
        niveau = niveau_d_acces(abonnement, timezone.localdate(), cree_le=cree_le, impaye_depuis=depuis)
        if niveau == COMPLET or (niveau == LECTURE and request.method in SAFE_METHODS):
            return self.get_response(request)
        resilie = abonnement is not None and abonnement.statut == Abonnement.RESILIE
        if niveau == BLOQUE:
            message = ("Votre abonnement est résilié : l'accès est fermé. Contactez l'exploitant pour le réactiver." if resilie else
                       f"Votre période d'essai de {ESSAI_JOURS_PAR_DEFAUT} jours est terminée : l'accès est fermé. Vos données sont conservées ; "
                       "contactez l'exploitant pour activer un abonnement.")
        else:
            message = ("Votre abonnement est résilié : vos données restent consultables, mais les modifier est impossible. Vous pouvez le renouveler depuis « Offre et abonnement »."
                       if resilie else
                       "Votre abonnement est en lecture seule (suspension ou impayé au-delà du délai de grâce) : modifier des données est impossible.")
        return render(request, "402.html", {"message": message}, status=402)
