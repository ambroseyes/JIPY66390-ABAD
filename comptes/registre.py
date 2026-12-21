"""Quel scénario depuis quel type de compte, et comment le construire depuis un formulaire (les scénarios ne sont PAS interchangeables)."""
from collections.abc import Mapping

from comptes.base import Transformation
from comptes.profil import CHAMPS_PROFIL
from comptes.transformations import (
    EquipeVersEntreprise,
    PersonnelVersProfessionnel,
    ProfessionnelVersEquipe,
    PromotionAdministrateur,
    RattachementOrganisation,
)
from core.models import TypeCompte

SCENARIOS_DE_TYPE = {
    PersonnelVersProfessionnel.scenario: PersonnelVersProfessionnel,
    ProfessionnelVersEquipe.scenario: ProfessionnelVersEquipe,
    EquipeVersEntreprise.scenario: EquipeVersEntreprise,
}
SCENARIO_SUIVANT = {
    TypeCompte.PERSONNEL: PersonnelVersProfessionnel.scenario,
    TypeCompte.PROFESSIONNEL: ProfessionnelVersEquipe.scenario,
    TypeCompte.EQUIPE: EquipeVersEntreprise.scenario,
}
MOT_DE_CONFIRMATION = "CONFIRMER"


def scenario_suivant(type_compte: str) -> str | None:
    return SCENARIO_SUIVANT.get(type_compte)


def construire(scenario: str, *, auteur, organisation, donnees: Mapping) -> Transformation | None:
    """La transformation `scenario` de l'agence, paramétrée par `donnees` (champs de formulaire) ; None si le scénario est inconnu."""
    classe = SCENARIOS_DE_TYPE.get(scenario)
    if classe is None:
        return None
    if classe is PersonnelVersProfessionnel:
        return classe(auteur=auteur, organisation=organisation, profil={c: donnees.get(c, "") for c in CHAMPS_PROFIL}, perimetre=donnees.get("perimetre", ""))
    if classe is EquipeVersEntreprise:
        return classe(auteur=auteur, organisation=organisation, siret=donnees.get("siret", ""))
    return classe(auteur=auteur, organisation=organisation)


def confirmation_donnee(donnees: Mapping) -> bool:
    """Confirmation explicite : la case cochée ET le mot de confirmation recopié."""
    return donnees.get("accepte") == "on" and (donnees.get("confirmation", "").strip().upper() == MOT_DE_CONFIRMATION)


__all__ = ["MOT_DE_CONFIRMATION", "PromotionAdministrateur", "RattachementOrganisation", "confirmation_donnee", "construire", "scenario_suivant"]
