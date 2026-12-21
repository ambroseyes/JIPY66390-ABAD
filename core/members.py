"""Gestion des membres d'une agence par son gérant (décision D9).

Retirer l'accès d'un membre = désactiver son compte (réversible), jamais le supprimer : ses fiches restent à
l'agence et la piste d'audit garde son acteur. Une agence garde toujours au moins un gérant actif.
"""
from django.contrib.auth import get_user_model
from django.db import transaction

from core import sessions
from core.models import Membre, Role


class DernierGerantError(Exception):
    """L'opération laisserait l'agence sans gérant actif."""


class AutoDesactivationError(Exception):
    """Un gérant ne peut pas désactiver son propre accès (il s'enfermerait dehors)."""


class CompteMultiAgenceError(Exception):
    """Le compte appartient à plusieurs agences : le désactiver couperait aussi des agences qui ne sont pas celle du gérant. On le retire de l'agence."""


def _verrouiller(organisation):
    """Fige les membres de l'agence pendant l'opération (évite deux retraits simultanés du dernier gérant)."""
    return list(Membre.objects.select_for_update().select_related("user").filter(organisation=organisation))


def _autres_gerants_actifs(membres, cible):
    return sum(1 for m in membres if m.pk != cible.pk and m.role == Role.GERANT and m.user.is_active)


def _est_gerant_actif(membre):
    return membre.role == Role.GERANT and membre.user.is_active


@transaction.atomic
def changer_role(membre_id, nouveau_role):
    """Renvoie (ancien_role, nouveau_role), ou None si rien ne change. DernierGerantError si le dernier gérant actif descend."""
    cible = Membre.objects.get(pk=membre_id)
    membres = _verrouiller(cible.organisation)
    cible = next(m for m in membres if m.pk == cible.pk)
    if cible.role == nouveau_role:
        return None
    if _est_gerant_actif(cible) and nouveau_role != Role.GERANT and _autres_gerants_actifs(membres, cible) == 0:
        raise DernierGerantError()
    ancien, cible.role, cible.role_agence = cible.role, nouveau_role, None  # IAM-2 : choisir un rôle système efface le rôle d'agence
    cible.save(update_fields=["role", "role_agence"])
    return ancien, nouveau_role


@transaction.atomic
def desactiver(membre_id, acteur):
    """Désactive le compte du membre ; renvoie False s'il l'était déjà."""
    cible = Membre.objects.get(pk=membre_id)
    if cible.user_id == acteur.pk:
        raise AutoDesactivationError()
    membres = _verrouiller(cible.organisation)
    cible = next(m for m in membres if m.pk == cible.pk)
    if not cible.user.is_active:
        return False
    if Membre.objects.filter(user_id=cible.user_id).exclude(pk=cible.pk).exists():
        raise CompteMultiAgenceError()
    if _est_gerant_actif(cible) and _autres_gerants_actifs(membres, cible) == 0:
        raise DernierGerantError()
    get_user_model().objects.filter(pk=cible.user_id).update(is_active=False)
    sessions.fermer_toutes(cible.user)  # IAM-6 : révocation immédiate, sans attendre la prochaine requête de l'appareil
    return True


@transaction.atomic
def retirer(membre_id, acteur):
    """Met fin à l'adhésion du membre À CETTE AGENCE seulement (son compte, ses autres agences et ses fiches ne bougent pas) ; renvoie l'agence quittée.

    Mêmes garde-fous qu'une désactivation : jamais soi-même, jamais le dernier gérant actif. Un compte sans autre agence reste actif mais sans agence : refus par défaut partout
    (`reprise_des_comptes` peut lui en recréer une).
    """
    cible = Membre.objects.get(pk=membre_id)
    if cible.user_id == acteur.pk:
        raise AutoDesactivationError()
    membres = _verrouiller(cible.organisation)
    cible = next(m for m in membres if m.pk == cible.pk)
    if _est_gerant_actif(cible) and _autres_gerants_actifs(membres, cible) == 0:
        raise DernierGerantError()
    organisation = cible.organisation
    cible.delete()
    return organisation


@transaction.atomic
def reactiver(membre_id):
    """Réactive le compte du membre ; renvoie False s'il l'était déjà."""
    cible = Membre.objects.select_related("user").get(pk=membre_id)
    if cible.user.is_active:
        return False
    get_user_model().objects.filter(pk=cible.user_id).update(is_active=True)
    return True
