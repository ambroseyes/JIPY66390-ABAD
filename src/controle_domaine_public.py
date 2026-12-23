"""Le domaine de confiance (DJANGO_DOMAINE_PUBLIC) est obligatoire hors développement : les liens envoyés par e-mail ne dépendent jamais de l'hôte de la requête.

Deux gardes : arrêt au démarrage (`exiger_domaine_public`, appelé par les réglages) et erreur de `manage.py check --deploy`.
"""
from django.conf import settings
from django.core.checks import Error, Tags, register

MESSAGE_DOMAINE_OBLIGATOIRE = (
    "DJANGO_DOMAINE_PUBLIC est obligatoire quand DJANGO_DEBUG n'est pas 'true' : nom de domaine seul de l'application, par exemple app.exemple.fr "
    "(il sert à bâtir les liens de réinitialisation et de connexion envoyés par e-mail).")
ID_DOMAINE_PUBLIC = "accounts.E001"


def exiger_domaine_public(debug: bool, domaine: str) -> None:
    if not debug and not domaine:
        raise RuntimeError(MESSAGE_DOMAINE_OBLIGATOIRE)


@register(Tags.security, deploy=True)
def verifier_domaine_public(app_configs, **kwargs):
    if settings.DEBUG or settings.DOMAINE_PUBLIC:
        return []
    return [Error(MESSAGE_DOMAINE_OBLIGATOIRE, id=ID_DOMAINE_PUBLIC)]
