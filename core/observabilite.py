"""Middleware d'observabilité : identifiant de requête (journaux et réponse) et métriques par route. Placé en premier : il enveloppe tout."""
import time

from django.urls import Resolver404, resolve

from core import metriques
from core.journalisation import (
    assainir_identifiant,
    fixer_identifiant,
    oublier_identifiant,
)


def _nom_de_route(request) -> str:
    try:
        return resolve(request.path_info).url_name or "sans_nom"
    except Resolver404:
        return "inconnue"


class ObservabiliteMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        identifiant = assainir_identifiant(request.headers.get("X-Request-ID"))
        jeton = fixer_identifiant(identifiant)
        debut = time.perf_counter()
        try:
            reponse = self.get_response(request)
            reponse["X-Request-ID"] = identifiant
            metriques.enregistrer(_nom_de_route(request), reponse.status_code, time.perf_counter() - debut)
            return reponse
        finally:
            oublier_identifiant(jeton)
