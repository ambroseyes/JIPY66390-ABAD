"""Gestionnaire 500 du projet (D-QA-2) : une panne de Redis (sessions) répond 503 avec le message lisible ; toute autre erreur garde la page 500 habituelle.

Django transforme chaque exception en réponse 500 couche par couche : un middleware extérieur ne la voit jamais. Le gestionnaire est appelé pendant que
l'exception est encore en cours de traitement, d'où `sys.exc_info()`. Ni l'adresse ni le message de Redis (mot de passe) ne sortent : trace dans le journal serveur seulement.
"""
import logging
import sys

from django.http import HttpResponse
from django.views.defaults import server_error
from redis.exceptions import RedisError

from core.pannes import MESSAGE_INDISPONIBLE

journal = logging.getLogger(__name__)


def erreur_500(request, template_name="500.html"):
    if isinstance(sys.exc_info()[1], RedisError):
        journal.error("cache de session indisponible", exc_info=True)
        return HttpResponse(MESSAGE_INDISPONIBLE, status=503, content_type="text/plain; charset=utf-8", headers={"Retry-After": "30"})
    return server_error(request, template_name)
