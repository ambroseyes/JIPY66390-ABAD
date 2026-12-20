"""Contrôle d'accès unique, côté serveur : `peut(user, permission)` (ADR-0005).

Refus par défaut : tout ce qui n'est pas explicitement accordé est refusé (utilisateur anonyme ou inactif, sans agence,
permission inconnue, rôle absent de la base, agence demandée différente de celle du membre).
"""
from django.contrib.auth.models import AbstractBaseUser

from core.agence_active import adhesion_active
from core.models import RoleDefini


def peut(user: AbstractBaseUser | None, permission: str, organisation=None) -> bool:
    """Vrai si le rôle de `user` accorde `permission` ; avec `organisation` (instance ou identifiant), seulement dans cette agence."""
    if user is None or not getattr(user, "is_authenticated", False) or not user.is_active or not permission:
        return False
    membre = adhesion_active(user).values_list("organisation_id", "role", "role_agence_id").first()
    if membre is None:
        return False
    organisation_id, role, role_agence_id = membre
    if organisation is not None and getattr(organisation, "pk", organisation) != organisation_id:
        return False
    if role_agence_id is not None:  # IAM-2 : le rôle d'agence fait foi, à condition d'être bien celui de CETTE agence (sinon : refus)
        return RoleDefini.objects.filter(pk=role_agence_id, organisation_id=organisation_id, systeme=False, permissions__code=permission).exists()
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
    if membre.role_agence_id is not None:
        codes = RoleDefini.objects.filter(pk=membre.role_agence_id, organisation_id=membre.organisation_id, systeme=False).values_list("permissions__code", flat=True)
        return role, frozenset(code for code in codes if code)
    codes = RoleDefini.objects.filter(organisation__isnull=True, code=role).values_list("permissions__code", flat=True)
    return role, frozenset(code for code in codes if code)

