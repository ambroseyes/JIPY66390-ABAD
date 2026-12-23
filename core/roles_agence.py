"""Rôles d'agence (IAM-2) : une agence compose un rôle à partir de permissions DÉLÉGABLES et l'attribue à un membre non gérant.

Garde-fous (refus par défaut) :
- seul le gérant crée, supprime et attribue ; chaque rôle appartient à SON agence ;
- la gestion de l'équipe, les tâches sensibles et le réglage d'autonomie ne se délèguent jamais (ils restent au gérant) ;
- la lecture est toujours comprise (écrire sans lire n'a pas de sens) ;
- un membre qui porte un rôle d'agence a pour rôle système de repli la lecture seule : supprimer le rôle ou le retirer ramène à la lecture seule, jamais plus haut ;
- un gérant ne reçoit pas de rôle d'agence (les règles « dernier gérant » restent celles du rôle système).
"""
import re

from django.db import transaction

from core.autorisation import peut
from core.catalogue import (
    DONNEES_ECRIRE,
    DONNEES_LIRE,
    DONNEES_SUPPRIMER,
    EQUIPE_GERER,
    FINANCE_CONSULTER,
    TACHES_VALIDER,
)
from core.models import Membre, Permission, Role, RoleDefini
from core.services import organisation_de

PERMISSIONS_DELEGABLES = (DONNEES_LIRE, DONNEES_ECRIRE, DONNEES_SUPPRIMER, TACHES_VALIDER, FINANCE_CONSULTER)
NOM_MAXIMUM = 100
ROLES_MAXIMUM = 20


class RoleRefuse(Exception):
    """Une opération sur les rôles d'agence est refusée ; le message est destiné à l'utilisateur."""


def _gerant(acteur):
    organisation = organisation_de(acteur)
    if organisation is None or not peut(acteur, EQUIPE_GERER, organisation):
        raise RoleRefuse("Seul le gérant de l'agence gère les rôles.")
    return organisation


def _code_de(nom):
    return re.sub(r"[^a-z0-9]+", "-", nom.casefold()).strip("-")[:50]


@transaction.atomic
def creer(acteur, nom, permissions):
    organisation = _gerant(acteur)
    nom = (nom or "").strip()
    code = _code_de(nom)
    if not nom or len(nom) > NOM_MAXIMUM or not code:
        raise RoleRefuse(f"Le nom du rôle est obligatoire ({NOM_MAXIMUM} caractères au plus).")
    demandees = set(permissions)
    if not demandees <= set(PERMISSIONS_DELEGABLES):
        raise RoleRefuse("Cette permission ne se délègue pas : la gestion de l'équipe et les tâches sensibles restent au gérant.")
    if DONNEES_LIRE not in demandees:
        raise RoleRefuse("Un rôle doit au moins permettre de consulter les données.")
    if RoleDefini.objects.filter(organisation=organisation, code=code).exists():
        raise RoleRefuse("Un rôle de ce nom existe déjà dans l'agence.")
    if RoleDefini.objects.filter(organisation=organisation).count() >= ROLES_MAXIMUM:
        raise RoleRefuse(f"Une agence ne peut pas définir plus de {ROLES_MAXIMUM} rôles.")
    role = RoleDefini.objects.create(organisation=organisation, code=code, nom=nom, systeme=False)
    role.permissions.set(Permission.objects.filter(code__in=demandees))
    return role


@transaction.atomic
def attribuer(acteur, membre, role):
    """Donne `role` (ou aucun : None) à `membre`. Le rôle système de repli devient la lecture seule."""
    organisation = _gerant(acteur)
    if membre.organisation_id != organisation.pk:
        raise RoleRefuse("Ce membre n'appartient pas à votre agence.")
    if role is not None:
        if role.organisation_id != organisation.pk or role.systeme:
            raise RoleRefuse("Ce rôle n'appartient pas à votre agence.")
        if membre.role == Role.GERANT:
            raise RoleRefuse("Un gérant garde son rôle système : il ne reçoit pas de rôle d'agence.")
    elif membre.role == Role.GERANT:
        return membre
    membre.role_agence = role
    membre.role = Role.LECTURE_SEULE
    membre.save(update_fields=["role_agence", "role"])
    return membre


@transaction.atomic
def supprimer(acteur, role):
    organisation = _gerant(acteur)
    if role.organisation_id != organisation.pk or role.systeme:
        raise RoleRefuse("Ce rôle n'appartient pas à votre agence.")
    Membre.objects.filter(role_agence=role).update(role=Role.LECTURE_SEULE)  # SET_NULL fait le reste à la suppression
    role.delete()
