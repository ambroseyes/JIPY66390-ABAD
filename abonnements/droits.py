"""Droits fonctionnels = fonctionnalités du PLAN ∩ permissions du RÔLE (dans cette agence), selon le niveau d'accès de l'abonnement.

Jamais déduits du nom ni de la famille de l'offre. Refus par défaut : utilisateur anonyme, inactif ou étranger à l'agence, fonctionnalité non cartographiée, accès fermé = rien.
Accès en lecture seule (suspendu, résilié) : seules les fonctionnalités qui n'exigent que la lecture restent. Sans abonnement : toutes les fonctionnalités cartographiées, selon le rôle.
"""
import datetime
from dataclasses import dataclass

from abonnements.models import Abonnement
from abonnements.services import BLOQUE, LECTURE, acces
from core.catalogue import DONNEES_LIRE, EQUIPE_GERER, permissions_du_role_systeme
from core.models import Membre, RoleDefini

FONCTIONNALITES_PERMISSIONS: dict[str, frozenset[str]] = {
    "documents_ged": frozenset({DONNEES_LIRE}), "export_csv": frozenset({DONNEES_LIRE}), "export_excel": frozenset({DONNEES_LIRE}),
    "graphe": frozenset({DONNEES_LIRE}), "api": frozenset({DONNEES_LIRE}),
    "roles_agence": frozenset({EQUIPE_GERER}), "multi_agences": frozenset({EQUIPE_GERER}),
}


@dataclass(frozen=True)
class DroitsFonctionnels:
    fonctionnalites: frozenset[str]
    permissions: frozenset[str]
    niveau: str

    def autorise(self, code: str) -> bool:
        return code in self.fonctionnalites


AUCUN = DroitsFonctionnels(frozenset(), frozenset(), BLOQUE)


def _permissions_du_membre(membre: Membre) -> frozenset[str]:
    if membre.role_agence_id is not None:
        codes = RoleDefini.objects.filter(pk=membre.role_agence_id, organisation_id=membre.organisation_id, systeme=False).values_list("permissions__code", flat=True)
        return frozenset(c for c in codes if c)
    return permissions_du_role_systeme(membre.role)


def droits_fonctionnels(user, organisation, aujourd_hui: datetime.date) -> DroitsFonctionnels:
    if user is None or not getattr(user, "is_authenticated", False) or not user.is_active:
        return AUCUN
    membre = Membre.objects.filter(user=user, organisation=organisation).first()
    if membre is None:
        return AUCUN
    niveau = acces(organisation, aujourd_hui)
    if niveau == BLOQUE:
        return DroitsFonctionnels(frozenset(), frozenset(), niveau)
    permissions = _permissions_du_membre(membre)
    if niveau == LECTURE:
        permissions &= {DONNEES_LIRE}
    abonnement = Abonnement.objects.select_related("plan").filter(organisation=organisation).first()
    offertes = (set(FONCTIONNALITES_PERMISSIONS) if abonnement is None
                else set(abonnement.plan.fonctionnalites.values_list("code", flat=True)))
    usage = frozenset(code for code in offertes if code in FONCTIONNALITES_PERMISSIONS and FONCTIONNALITES_PERMISSIONS[code] <= permissions)
    return DroitsFonctionnels(usage, frozenset(permissions), niveau)
