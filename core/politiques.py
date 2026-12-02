"""Points d'extension de la plateforme : des garde-fous que d'autres couches (facturation, quotas) branchent, sans que `core` les connaisse.

`core` reste indépendant : il appelle `verifier_invitation`, et une couche optionnelle enregistre sa règle au démarrage. Aucune règle enregistrée :
aucune limite (comportement d'avant).
"""
from collections.abc import Callable


class InvitationRefuseeError(ValueError):
    """Une invitation est refusée par une règle de la plateforme (quota de places, par exemple) ; le message est lisible."""


_GARDES_INVITATION: list[Callable] = []


def enregistrer_garde_invitation(garde: Callable) -> None:
    """`garde(organisation)` lève `InvitationRefuseeError` pour refuser. Rejouable : une garde déjà enregistrée n'est pas dupliquée."""
    if garde not in _GARDES_INVITATION:
        _GARDES_INVITATION.append(garde)


def verifier_invitation(organisation) -> None:
    for garde in _GARDES_INVITATION:
        garde(organisation)
