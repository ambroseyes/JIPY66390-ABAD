"""Contrôle d'accès unique, côté serveur : `peut(user, permission)` (ADR-0005).

Refus par défaut : tout ce qui n'est pas explicitement accordé est refusé (utilisateur anonyme ou inactif, sans agence,
permission inconnue, rôle absent de la base, agence demandée différente de celle du membre).
"""
from django.contrib.auth.models import AbstractBaseUser

from core.models import Membre, RoleDefini


def peut(user: AbstractBaseUser | None, permission: str, organisation=None) -> bool:
    """Vrai si le rôle de `user` accorde `permission` ; avec `organisation` (instance ou identifiant), seulement dans cette agence."""
    if user is None or not getattr(user, "is_authenticated", False) or not user.is_active or not permission:
        return False
    membre = Membre.objects.filter(user=user).values_list("organisation_id", "role").first()
    if membre is None:
        return False
    organisation_id, role = membre
    if organisation is not None and getattr(organisation, "pk", organisation) != organisation_id:
        return False
    return RoleDefini.objects.filter(organisation__isnull=True, code=role, permissions__code=permission).exists()


def role_et_permissions(user: AbstractBaseUser | None) -> tuple[str | None, frozenset[str]]:
    """(rôle, permissions) de `user` en une seule lecture (`user.membre`, puis les permissions du rôle) ; même refus par défaut que `peut` : `(None, frozenset())` pour un utilisateur
    anonyme, inactif ou sans agence. Sert à décider d'un affichage entier sans refaire `peut` pour chaque permission ; `peut` reste la référence."""
    if user is None or not getattr(user, "is_authenticated", False) or not user.is_active:
        return None, frozenset()
    # Relation déjà chargée par la requête (processeur de contexte, navigation) : pas de nouvelle recherche. Absente (RelatedObjectDoesNotExist
    # est un AttributeError) : pas de rôle. Un objet `user` réutilisé après un changement de rôle doit être rechargé par l'appelant.
    membre = getattr(user, "membre", None)
    role = membre.role if membre is not None else None
    if role is None:
        return None, frozenset()
    codes = RoleDefini.objects.filter(organisation__isnull=True, code=role).values_list("permissions__code", flat=True)
    return role, frozenset(code for code in codes if code)

