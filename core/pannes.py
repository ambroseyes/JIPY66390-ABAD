"""Traduit une panne de base de données en erreur MÉTIER lisible : journalisée avec son détail, jamais montrée avec lui.

Un service décoré ne laisse sortir qu'une seule erreur de son domaine ; l'écran qui l'appellera n'a qu'à afficher le message. La transaction du service
est déjà annulée quand l'erreur sort (le décorateur enveloppe l'appel entier). Les violations de contrainte (`IntegrityError`) ne sont pas traduites :
ce sont des défauts de logique ou des courses, jamais « réessayez dans un instant ».
"""
import functools
import logging

from django.db import DatabaseError, IntegrityError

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
