"""Une classe par scénario de transformation (voir `comptes.base.Transformation`)."""
from comptes.transformations.equipe_entreprise import EquipeVersEntreprise
from comptes.transformations.personnel_pro import PersonnelVersProfessionnel
from comptes.transformations.pro_equipe import ProfessionnelVersEquipe
from comptes.transformations.promotion import PromotionAdministrateur
from comptes.transformations.rattachement import RattachementOrganisation

__all__ = ["EquipeVersEntreprise", "PersonnelVersProfessionnel", "ProfessionnelVersEquipe", "PromotionAdministrateur", "RattachementOrganisation"]
