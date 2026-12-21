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
    enregistrer_compteur("agences", agences_gerees)


def agences_gerees(organisation) -> int:
    """Nombre d'agences où les gérants de `organisation` sont eux-mêmes gérants (elle comprise) : c'est ce que le plan « Entreprise » ouvre à plusieurs."""
    from core.models import Membre, Role

    gerants = Membre.objects.filter(organisation=organisation, role=Role.GERANT).values("user")
    return Membre.objects.filter(user__in=gerants, role=Role.GERANT).values("organisation").distinct().count()
