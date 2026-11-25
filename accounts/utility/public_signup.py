"""Garde de l'inscription publique : tant que le réglage PUBLIC_SIGNUP est fermé, les pages d'inscription n'existent pas (404)."""
from functools import wraps

from django.conf import settings
from django.http import Http404


def inscription_publique_requise(vue):
    @wraps(vue)
    def enveloppe(request, *args, **kwargs):
        if not settings.PUBLIC_SIGNUP:
            raise Http404
        return vue(request, *args, **kwargs)
    return enveloppe


class InscriptionPubliqueRequise:
    """Pour une vue en classe : à placer avant View dans les parents (le test se fait avant tout traitement, GET comme POST)."""

    def dispatch(self, request, *args, **kwargs):
        if not settings.PUBLIC_SIGNUP:
            raise Http404
        return super().dispatch(request, *args, **kwargs)
