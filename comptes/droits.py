"""Qui peut demander une transformation : on réutilise `core.autorisation.peut`, évalué DANS l'agence concernée (jamais l'agence active par hasard)."""
import copy

from comptes.models import ProprieteOrganisation
from core import agence_active
from core.autorisation import peut
from core.catalogue import EQUIPE_GERER
from core.models import Membre, Role


def peut_dans(user, organisation, permission: str = EQUIPE_GERER) -> bool:
    if user is None or organisation is None:
        return False
    vue = copy.copy(user)                       # copie : l'agence active de l'objet appelant n'est pas modifiée
    agence_active.activer(vue, organisation.pk)
    return peut(vue, permission, organisation)


def est_gerant(user, organisation) -> bool:
    """Gérant de l'agence (rôle système) ET autorisé à la gérer : seul ce rôle peut changer le type de compte ou promouvoir."""
    if user is None or organisation is None or not Membre.objects.filter(user=user, organisation=organisation, role=Role.GERANT).exists():
        return False
    return peut_dans(user, organisation)


def proprietaire_de(organisation):
    """Propriétaire explicite, sinon le gérant actif le plus ancien (agences créées avant l'existence du transfert). None si aucun."""
    if organisation is None:
        return None
    propriete = ProprieteOrganisation.objects.select_related("proprietaire").filter(organisation=organisation).first()
    if propriete is not None:
        return propriete.proprietaire
    adhesion = Membre.objects.select_related("user").filter(organisation=organisation, role=Role.GERANT, user__is_active=True).order_by("pk").first()
    return adhesion.user if adhesion else None
