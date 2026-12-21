"""Transfert de propriété : réservé au propriétaire actuel, avec ré-authentification (mot de passe ressaisi), motif obligatoire, confirmation explicite et journal.

Le nouveau propriétaire devient gérant s'il ne l'était pas ; l'ancien propriétaire reste gérant (il peut ensuite partir).
"""
from django.utils import timezone

from comptes import droits
from comptes.base import Mutation, Transformation
from comptes.erreurs import TransformationRefuseeError
from comptes.models import EvenementCompte, ProprieteOrganisation
from core import members
from core.models import Membre, Role


class TransfertPropriete(Transformation):
    scenario = "transfert_propriete"
    titre = "Transférer la propriété de l'organisation"
    motif_obligatoire = True

    def __init__(self, *, auteur, organisation, cible, mot_de_passe: str = ""):
        super().__init__(auteur=auteur, organisation=organisation)
        self.cible = cible
        self.mot_de_passe = mot_de_passe or ""

    def _verrouiller(self) -> None:
        super()._verrouiller()
        list(Membre.objects.select_for_update().filter(organisation=self.organisation))

    def _refus_autorisation(self) -> str | None:
        if self._deja_applique():
            return None
        if self.organisation is None or not droits.est_gerant(self.auteur, self.organisation) or droits.proprietaire_de(self.organisation) != self.auteur:
            return "Seul le propriétaire actuel de l'organisation peut en transférer la propriété."
        return None

    def _deja_applique(self) -> bool:
        return (self.organisation is not None and self.cible is not None and droits.proprietaire_de(self.organisation) == self.cible
                and EvenementCompte.objects.filter(scenario=self.scenario, organisation=self.organisation, auteur_identifiant=self.auteur.pk, cible=self.cible).exists())

    def _adhesion_cible(self):
        return Membre.objects.select_related("user").filter(user=self.cible, organisation=self.organisation).first()

    def _bloqueurs(self) -> list[str]:
        adhesion = self._adhesion_cible()
        if self.cible is None or self.cible == self.auteur:
            return ["Choisissez un autre membre comme nouveau propriétaire."]
        if adhesion is None:
            return ["Le nouveau propriétaire doit déjà être membre de l'organisation."]
        return [] if adhesion.user.is_active else ["Le compte du nouveau propriétaire est désactivé."]

    def _decrire(self) -> dict:
        nom = self.cible.get_full_name() or self.cible.email if self.cible else "—"
        return {
            "situation_actuelle": (f"Propriétaire actuel : {self.auteur.get_full_name() or self.auteur.email}",),
            "situation_future": (f"Nouveau propriétaire : {nom} (gérant)", "Vous restez gérant."),
            "limitations": ("Seul le propriétaire peut transférer la propriété ; vous ne pourrez plus le faire ensuite.",),
            "consequences_donnees": ("Aucune donnée n'est modifiée ni déplacée.", "Un événement immuable trace le transfert, son motif et son auteur."),
            "actions_necessaires": ("Ressaisir votre mot de passe, indiquer un motif et confirmer.",),
        }

    def appliquer(self, *, motif: str = ""):
        if not self.auteur.check_password(self.mot_de_passe):
            raise TransformationRefuseeError(["Mot de passe incorrect : une ré-authentification récente est exigée pour transférer la propriété."])
        return super().appliquer(motif=motif)

    def _muter(self) -> Mutation:
        adhesion = self._adhesion_cible()
        avant = {"proprietaire": self.auteur.pk, "role_cible": adhesion.role}
        if adhesion.role != Role.GERANT or adhesion.role_agence_id is not None:
            members.changer_role(adhesion.pk, Role.GERANT)
        ProprieteOrganisation.objects.update_or_create(organisation=self.organisation, defaults={"proprietaire": self.cible, "depuis": timezone.now()})
        return Mutation(avant=avant, apres={"proprietaire": self.cible.pk, "role_cible": Role.GERANT}, organisation=self.organisation, cible=self.cible)
