"""Traduit une panne de base de données en erreur MÉTIER lisible : journalisée avec son détail, jamais montrée avec lui.

Un service décoré ne laisse sortir qu'une seule erreur de son domaine ; l'écran qui l'appellera n'a qu'à afficher le message. La transaction du service
est déjà annulée quand l'erreur sort (le décorateur enveloppe l'appel entier). Les violations de contrainte (`IntegrityError`) ne sont pas traduites :
ce sont des défauts de logique ou des courses, jamais « réessayez dans un instant ».
"""
import functools
import logging

from django.db import DatabaseError, IntegrityError
from django.http import HttpResponse

MESSAGE_INDISPONIBLE = "Le service est momentanément indisponible : réessayez dans un instant. Rien n'a été modifié."


def traduire_panne_de_base(erreur_metier: type[Exception], journal: logging.Logger):
    """Décorateur : `DatabaseError` (hors `IntegrityError`) devient `erreur_metier(MESSAGE_INDISPONIBLE)`, journalisée par `journal`."""
    def decorateur(fonction):
        @functools.wraps(fonction)
        def enveloppe(*args, **kwargs):
            try:
                return fonction(*args, **kwargs)
            except IntegrityError:
                raise
            except DatabaseError as panne:
                journal.exception("%s : base de données indisponible", fonction.__qualname__)
                raise erreur_metier(MESSAGE_INDISPONIBLE) from panne
        return enveloppe
    return decorateur


def sans_panne_de_base(journal: logging.Logger):
    """Décorateur de VUE : une base indisponible donne un 503 lisible avec `Retry-After`, journalisé avec son détail, jamais montré avec lui."""
    def decorateur(vue):
        @functools.wraps(vue)
        def enveloppe(request, *args, **kwargs):
            try:
                return vue(request, *args, **kwargs)
            except DatabaseError:
                journal.exception("%s : base de données indisponible", vue.__qualname__)
                return HttpResponse(MESSAGE_INDISPONIBLE, status=503, content_type="text/plain; charset=utf-8", headers={"Retry-After": "30"})
        return enveloppe
    return decorateur
