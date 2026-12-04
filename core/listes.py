"""Tri par colonne et recherche des listes d'entités (phase C, lot C4b).

Une liste déclare une `ConfigurationListe` : les colonnes triables (clé d'adresse -> champ ou annotation de la requête), les champs texte cherchés
et son ordre par défaut. Adresse : `?tri=<clé>&sens=asc|desc&q=<texte>` (et `?page=N`, voir core/pagination.py).

Sûreté : seule une clé DÉCLARÉE choisit le champ trié (jamais un nom venu de l'adresse) ; un sens autre que `desc` est `asc` ; le terme est borné à
TERME_MAXIMUM caractères et cherché en `icontains` (Django échappe `%` et `_`). Ne déclarer en `recherche` que des champs sans secret (une clé privée
ne doit pas pouvoir se deviner par la recherche). L'ordre se termine toujours par `pk` : la pagination exige un ordre stable.
"""
from dataclasses import dataclass

from django.db.models import Q

TERME_MAXIMUM = 100


@dataclass(frozen=True)
class ConfigurationListe:
    colonnes: dict[str, str]          # clé de colonne -> champ de tri
    recherche: tuple[str, ...]        # champs texte cherchés (`icontains`)
    ordre_par_defaut: tuple[str, ...] = ("pk",)


@dataclass(frozen=True)
class EtatListe:
    tri: str | None
    sens: str
    terme: str


def lire_etat(requete, configuration: ConfigurationListe) -> EtatListe:
    tri = requete.GET.get("tri")
    return EtatListe(
        tri=tri if tri in configuration.colonnes else None,
        sens="desc" if requete.GET.get("sens") == "desc" else "asc",
        terme=(requete.GET.get("q") or "").strip()[:TERME_MAXIMUM],
    )


def appliquer(elements, configuration: ConfigurationListe, etat: EtatListe):
    """Les éléments filtrés par la recherche puis ordonnés (colonne choisie, sinon ordre par défaut ; `pk` en départage)."""
    if etat.terme and configuration.recherche:
        condition = Q()
        for champ in configuration.recherche:
            condition |= Q(**{f"{champ}__icontains": etat.terme})
        elements = elements.filter(condition)
    if etat.tri:
        prefixe = "-" if etat.sens == "desc" else ""
        return elements.order_by(f"{prefixe}{configuration.colonnes[etat.tri]}", "pk")
    return elements.order_by(*configuration.ordre_par_defaut)
