"""Catalogue des permissions et des rôles système (ADR-0005, refus par défaut).

Les droits de données et d'équipe reproduisent exactement les règles qui étaient codées dans `core.middleware` et `core.permissions`.
Les droits « tâches » (moteur d'autonomie) sont nouveaux : le collaborateur valide les actions à faible risque, le gérant seul valide les
actions sensibles et règle le niveau d'autonomie. `assurer_catalogue` est rejouable ; elle remet les rôles système à l'état du catalogue
(un rôle système n'est pas configurable : un rôle d'agence le sera).
"""
from django.db import DEFAULT_DB_ALIAS, connections

from core.models import Permission, Role, RoleDefini

DONNEES_LIRE = "donnees.lire"
DONNEES_ECRIRE = "donnees.ecrire"
DONNEES_SUPPRIMER = "donnees.supprimer"
EQUIPE_GERER = "equipe.gerer"
TACHES_VALIDER = "taches.valider"
TACHES_VALIDER_SENSIBLE = "taches.valider_sensible"
TACHES_CONFIGURER = "taches.configurer"
COMPTA_CLOTURER = "compta.cloturer"
FINANCE_CONSULTER = "finance.consulter"

PERMISSIONS = (
    (DONNEES_LIRE, "Consulter les données de l'agence"),
    (DONNEES_ECRIRE, "Créer et modifier les données de l'agence"),
    (DONNEES_SUPPRIMER, "Supprimer des données de l'agence"),
    (EQUIPE_GERER, "Gérer les membres et les invitations de l'agence"),
    (TACHES_VALIDER, "Valider, refuser, annuler ou reprendre une tâche à faible risque"),
    (TACHES_VALIDER_SENSIBLE, "Valider ou reprendre une tâche financière, juridique, irréversible ou sensible"),
    (TACHES_CONFIGURER, "Régler le niveau d'autonomie des actions de l'agence"),
    (COMPTA_CLOTURER, "Clôturer une période comptable (irréversible)"),
    (FINANCE_CONSULTER, "Consulter, modifier et exporter les données financières (loyers, règlements, relances, comptabilité, prêts, trésorerie)"),
)

ROLES_SYSTEME = {
    Role.GERANT: (DONNEES_LIRE, DONNEES_ECRIRE, DONNEES_SUPPRIMER, EQUIPE_GERER, TACHES_VALIDER, TACHES_VALIDER_SENSIBLE,
                  TACHES_CONFIGURER, COMPTA_CLOTURER, FINANCE_CONSULTER),
    Role.COLLABORATEUR: (DONNEES_LIRE, DONNEES_ECRIRE, TACHES_VALIDER, FINANCE_CONSULTER),
    Role.LECTURE_SEULE: (DONNEES_LIRE, FINANCE_CONSULTER),
}


def permissions_du_role_systeme(code) -> frozenset[str]:
    """Permissions d'un rôle système, lues dans le catalogue (sans requête) ; un code inconnu n'accorde rien (refus par défaut).

    Sert aux gabarits, où l'on ne fait qu'afficher ou masquer une action ; l'autorité reste `core.autorisation.peut`, côté serveur."""
    return frozenset(ROLES_SYSTEME.get(code, ()))


def _tables_presentes(using):
    existantes = set(connections[using].introspection.table_names())
    return {Permission._meta.db_table, RoleDefini._meta.db_table} <= existantes


def assurer_catalogue(using=DEFAULT_DB_ALIAS, **_signal):
    """Crée ou remet à jour permissions et rôles système. Accepte les arguments d'un signal `post_migrate`.

    Ne fait rien tant que les tables n'existent pas : un retour arrière de migration (`migrate core 0003`) déclenche aussi `post_migrate`.
    """
    if not _tables_presentes(using):
        return
    permissions = {}
    for code, libelle in PERMISSIONS:
        permissions[code], _ = Permission.objects.update_or_create(code=code, defaults={"libelle": libelle})
    for code, attendues in ROLES_SYSTEME.items():
        libelle = Role(code).label
        role, _ = RoleDefini.objects.update_or_create(
            organisation=None, code=code.value, defaults={"nom": libelle, "systeme": True})
        role.permissions.set([permissions[code_permission] for code_permission in attendues])
