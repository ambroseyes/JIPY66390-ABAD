"""Totaux du relevé des règlements PAR DEVISE (INV-19) : jamais d'addition entre devises, aucune conversion.

Les exports (écran, PDF, XLSX, CSV) lisent leurs totaux ici, à partir des seules lignes du `Releve` de la requête métier : mêmes lignes, mêmes totaux.
Aujourd'hui aucun modèle ne porte de devise : tout mouvement est en euros (`DEVISE_PAR_DEFAUT`). Un mouvement qui exposera un attribut `devise` sera séparé
sans autre changement ; ajouter une devise réelle demande une migration validée (dette D-L4-02), pas une conversion.
"""
from dataclasses import dataclass
from decimal import Decimal

from md_locative.models import MouvementLoyer

DEVISE_PAR_DEFAUT = "EUR"
ZERO = Decimal("0.00")


@dataclass(frozen=True)
class TotalDevise:
    devise: str
    encaisse: Decimal
    annule: Decimal
    net: Decimal


def devise_du_mouvement(mouvement) -> str:
    return (getattr(mouvement, "devise", None) or DEVISE_PAR_DEFAUT).upper()


def totaux_par_devise(releve) -> tuple:
    """Un `TotalDevise` par devise présente, triés par code ; un relevé vide donne un total nul en euros (un total vide ne disparaît pas)."""
    encaisse, annule = {}, {}
    for mouvement in releve.lignes:
        cible = encaisse if mouvement.sens == MouvementLoyer.REGLEMENT else annule
        devise = devise_du_mouvement(mouvement)
        cible[devise] = cible.get(devise, ZERO) + mouvement.montant
        (annule if cible is encaisse else encaisse).setdefault(devise, ZERO)
    devises = sorted(encaisse) or [DEVISE_PAR_DEFAUT]
    return tuple(TotalDevise(d, encaisse.get(d, ZERO), annule.get(d, ZERO), encaisse.get(d, ZERO) - annule.get(d, ZERO)) for d in devises)


def est_mono_euro(totaux) -> bool:
    return [t.devise for t in totaux] == [DEVISE_PAR_DEFAUT]
