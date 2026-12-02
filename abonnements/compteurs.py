"""Compteurs de consommation par ressource. Les modules métier enregistrent LEUR compteur : la facturation ne les importe jamais."""
from collections.abc import Callable

_COMPTEURS: dict[str, Callable] = {}


def enregistrer_compteur(ressource: str, compteur: Callable) -> None:
    """`compteur(organisation)` renvoie la consommation actuelle (entier). Rejouable."""
    _COMPTEURS[ressource] = compteur


def compteur_de(ressource: str):
    return _COMPTEURS.get(ressource)


def enregistrer_compteurs_de_la_plateforme() -> None:
    from core.models import Invitation, Membre

    def places(organisation):
        return Membre.objects.filter(organisation=organisation).count() + Invitation.objects.filter(organisation=organisation).en_attente().count()

    enregistrer_compteur("utilisateurs", places)
