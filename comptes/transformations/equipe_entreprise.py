"""Équipe → entreprise : exige l'identification légale de l'entreprise (SIRET) ; le reste de l'agence est inchangé."""
from comptes import profil as profil_pro
from comptes.models import ProfilProfessionnel
from comptes.transformations.type_compte import TransformationDeType
from core.models import TypeCompte


class EquipeVersEntreprise(TransformationDeType):
    scenario = "equipe_vers_entreprise"
    titre = "Passer en entreprise"
    source, cible = TypeCompte.EQUIPE, TypeCompte.ENTREPRISE
    fonctionnalites = ("Identification légale de l'entreprise (SIRET) sur ses documents.", "Gouvernance : plusieurs administrateurs, promotions journalisées.")
    limitations = ("Le SIRET devient obligatoire ; les fonctions réservées aux entreprises dépendent de votre offre.",)

    def __init__(self, *, auteur, organisation, siret: str = ""):
        super().__init__(auteur=auteur, organisation=organisation)
        self.siret = (siret or "").strip()

    def _profil(self) -> dict:
        existant = profil_pro.instantane(self.organisation)
        return profil_pro.nettoyer({**existant, "siret": self.siret or existant.get("siret", "")})

    def _bloqueurs_propres(self) -> list[str]:
        if not ProfilProfessionnel.objects.filter(organisation=self.organisation).exists():
            return ["Le profil professionnel de l'agence est introuvable : complétez-le d'abord."]
        return profil_pro.erreurs(self._profil(), siret_obligatoire=True)

    def _actions_necessaires(self) -> tuple[str, ...]:
        return ("Disposer du numéro SIRET (14 chiffres) de l'entreprise.",)

    def _modifier(self) -> dict:
        avant = profil_pro.instantane(self.organisation)
        profil_pro.enregistrer(self.organisation, self._profil())
        return {"profil": profil_pro.instantane(self.organisation), "profil_avant": avant}
