"""Consommation de l'agence face aux quotas de sa formule (lecture seule, pour l'écran « Offre et abonnement »)."""
from dataclasses import dataclass

from abonnements.compteurs import compteur_de

LIBELLES = {"utilisateurs": "Utilisateurs", "agences": "Agences", "stockage_mo": "Stockage (Mo)", "documents": "Documents"}
LIBELLES_FONCTIONNALITES = {
    "documents_ged": "Documents (GED)", "export_csv": "Exports CSV", "export_excel": "Exports Excel", "graphe": "Graphe des relations",
    "roles_agence": "Rôles personnalisés", "multi_agences": "Plusieurs agences", "api": "Accès API",
}


@dataclass(frozen=True)
class LigneConsommation:
    libelle: str
    consommation: int
    limite: int | None
    depassee: bool


def libelle_ressource(ressource: str) -> str:
    return LIBELLES.get(ressource, ressource)


def libelle_fonctionnalite(code: str) -> str:
    return LIBELLES_FONCTIONNALITES.get(code, code)


def lignes(organisation, plan) -> list[LigneConsommation]:
    resultat = []
    for quota in plan.quotas.order_by("ressource"):
        compteur = compteur_de(quota.ressource)
        valeur = compteur(organisation) if compteur is not None else 0
        resultat.append(LigneConsommation(libelle_ressource(quota.ressource), valeur, quota.limite, valeur > quota.limite))
    return resultat
