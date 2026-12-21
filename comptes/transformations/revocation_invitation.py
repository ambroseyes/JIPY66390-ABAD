"""Révocation d'une invitation en attente : le jeton cesse immédiatement de fonctionner. Réservé à qui gère l'équipe de CETTE organisation."""
from django.utils import timezone

from comptes import droits
from comptes.base import Mutation, Transformation
from core.models import Invitation


class RevocationInvitation(Transformation):
    scenario = "revocation_invitation"
    titre = "Révoquer une invitation"

    def __init__(self, *, auteur, organisation, invitation_id):
        super().__init__(auteur=auteur, organisation=organisation)
        self.invitation_id = invitation_id
        self.invitation = self._charger()

    def _charger(self, verrou: bool = False):
        if self.organisation is None:
            return None
        requete = Invitation.objects.select_for_update() if verrou else Invitation.objects
        return requete.filter(pk=self.invitation_id, organisation=self.organisation).first()       # jamais l'invitation d'une autre organisation

    def _verrouiller(self) -> None:
        super()._verrouiller()
        self.invitation = self._charger(verrou=True)        # même verrou que l'acceptation : révocation et acceptation simultanées ne peuvent pas toutes deux réussir

    def _refus_autorisation(self) -> str | None:
        if self.organisation is None or not droits.peut_dans(self.auteur, self.organisation):
            return "Vous n'avez pas le droit de gérer les invitations de cette organisation."
        return None

    def _deja_applique(self) -> bool:
        return self.invitation is not None and self.invitation.revoquee_le is not None

    def _bloqueurs(self) -> list[str]:
        if self.invitation is None:
            return ["Cette invitation n'existe pas dans cette organisation."]
        if self.invitation.utilisee_le is not None:
            return ["Cette invitation a déjà été acceptée : retirez le membre à la place."]
        return [] if self.invitation.est_valide() else ["Cette invitation a expiré."]

    def _decrire(self) -> dict:
        adresse = self.invitation.email if self.invitation else "—"
        return {
            "situation_actuelle": (f"Invitation en attente pour {adresse}.",),
            "situation_future": ("Le lien reçu ne fonctionne plus.",),
            "consequences_donnees": ("Aucune donnée n'est modifiée ; la personne peut être invitée de nouveau.",),
            "actions_necessaires": ("Confirmer la révocation.",),
        }

    def _muter(self) -> Mutation:
        self.invitation.revoquee_le = timezone.now()
        self.invitation.save(update_fields=["revoquee_le"])
        return Mutation(avant={"revoquee": False}, apres={"revoquee": True, "invitation_id": self.invitation.pk},
                        organisation=self.organisation, cle=f"{self.scenario}:{self.invitation.pk}")
