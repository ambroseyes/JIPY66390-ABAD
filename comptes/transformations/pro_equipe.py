"""Professionnel → équipe : l'agence peut accueillir plusieurs membres (sous réserve du quota de places de l'offre)."""
from comptes.transformations.type_compte import TransformationDeType
from core.models import TypeCompte


class ProfessionnelVersEquipe(TransformationDeType):
    scenario = "professionnel_vers_equipe"
    titre = "Passer en équipe"
    source, cible = TypeCompte.PROFESSIONNEL, TypeCompte.EQUIPE
    fonctionnalites = ("Invitation de collaborateurs et de membres en lecture seule.", "Rôles d'agence personnalisés.")
    limitations = ("Le nombre de membres reste limité par le quota de places de votre offre.",)

    def _actions_necessaires(self) -> tuple[str, ...]:
        return ("Inviter vos collaborateurs depuis la page « Équipe » (chacun accepte son invitation).",)
