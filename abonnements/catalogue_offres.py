"""Catalogue des offres XXL-LOCKIMMO : Personnel, Professionnel, Équipe, Entreprise.

ATTENTION : les prix ci-dessous sont PROVISOIRES (D-SAAS-1 : prix non décidés) ; ils servent à calculer les frais de changement de formule et sont à valider avant toute
mise en vente. `semer_offres` ne modifie JAMAIS un plan déjà présent (l'exploitant garde la main sur ses prix et ses limites). Quota absent = illimité.
Fonctionnalités : codes lus par `fonctionnalite_active` ; une agence sans abonnement garde l'accès complet (comportement existant).
"""
from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class OffreCatalogue:
    code: str
    nom: str
    famille: str
    rang: int
    prix_mensuel: Decimal
    quotas: tuple[tuple[str, int], ...]
    fonctionnalites: tuple[str, ...]
    preavis_jours: int = 30


BASE = ("documents_ged", "export_csv")
OFFRES = (
    OffreCatalogue("personnel", "Personnel", "personnel", 1, Decimal("0.00"),
                   (("utilisateurs", 1), ("agences", 1), ("stockage_mo", 1024), ("documents", 500)), BASE),
    OffreCatalogue("professionnel", "Professionnel", "professionnel", 2, Decimal("29.00"),
                   (("utilisateurs", 3), ("agences", 1), ("stockage_mo", 10240), ("documents", 5000)), BASE + ("export_excel", "graphe")),
    OffreCatalogue("equipe", "Équipe", "equipe", 3, Decimal("79.00"),
                   (("utilisateurs", 15), ("agences", 1), ("stockage_mo", 51200)), BASE + ("export_excel", "graphe", "roles_agence")),
    OffreCatalogue("entreprise", "Entreprise", "entreprise", 4, Decimal("199.00"),
                   (("utilisateurs", 100), ("agences", 10), ("stockage_mo", 512000)), BASE + ("export_excel", "graphe", "roles_agence", "multi_agences", "api")),
)
