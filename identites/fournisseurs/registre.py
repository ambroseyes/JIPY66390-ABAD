"""Registre des fournisseurs : l'ajout d'un fournisseur tient en une classe et une ligne ici."""
from identites.fournisseurs.apple import Apple
from identites.fournisseurs.base import Fournisseur
from identites.fournisseurs.google import Google
from identites.fournisseurs.microsoft import Microsoft

_REGISTRE: dict[str, Fournisseur] = {}


def enregistrer(fournisseur: Fournisseur) -> None:
    _REGISTRE[fournisseur.code] = fournisseur


def obtenir(code: str) -> Fournisseur | None:
    """Le fournisseur configuré de ce code, sinon None (inconnu ou non configuré : on ne simule pas)."""
    fournisseur = _REGISTRE.get(code)
    return fournisseur if fournisseur is not None and fournisseur.est_configure() else None


def connu(code: str) -> Fournisseur | None:
    return _REGISTRE.get(code)


def disponibles() -> list[Fournisseur]:
    return [f for f in _REGISTRE.values() if f.est_configure()]


def tous() -> list[Fournisseur]:
    return list(_REGISTRE.values())


for _classe in (Google, Microsoft, Apple):
    enregistrer(_classe())
