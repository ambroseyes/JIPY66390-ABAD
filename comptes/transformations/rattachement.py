"""Individuel → membre d'une organisation existante, PAR INVITATION : jamais de droit d'administration, jamais de partage de ses données personnelles.

On réutilise `core.invitations` (jeton à usage unique, rôles invitables sans « gérant »). Le compte garde son agence personnelle ; il gagne une adhésion de plus.
"""
from comptes import droits, offres
from comptes.base import Mutation, Transformation
from comptes.erreurs import TransformationRefuseeError
from core.catalogue import permissions_du_role_systeme
from core.invitations import (
    TAILLE_MAX_JETON,
    AutreAdresseError,
    InvitationInvalideError,
    accepter_pour_compte_existant,
    hacher,
    normaliser,
)
from core.models import INVITABLE_ROLES, Invitation, Membre, Role
from core.scope import verrouiller_agence


class RattachementOrganisation(Transformation):
    scenario = "rattachement_organisation"
    titre = "Rejoindre une organisation"

    def __init__(self, *, auteur, jeton: str):
        self.jeton = jeton or ""
        self.invitation = None
        if self.jeton and len(self.jeton) <= TAILLE_MAX_JETON:
            self.invitation = Invitation.objects.select_related("organisation", "invite_par").filter(jeton_hash=hacher(self.jeton)).first()
        super().__init__(auteur=auteur, organisation=self.invitation.organisation if self.invitation else None)

    def _verrouiller(self) -> None:
        if self.invitation is None:
            return
        self.organisation = verrouiller_agence(self.organisation)
        self.invitation = Invitation.objects.select_for_update(of=("self",)).select_related("organisation", "invite_par").get(pk=self.invitation.pk)

    def _refus_autorisation(self) -> str | None:
        if self.auteur is None or not getattr(self.auteur, "is_authenticated", False) or not self.auteur.is_active:
            return "Connectez-vous avec le compte invité pour rejoindre une organisation."
        return None

    def _est_membre(self) -> bool:
        return self.organisation is not None and Membre.objects.filter(user=self.auteur, organisation=self.organisation).exists()

    def _deja_applique(self) -> bool:
        return self.invitation is not None and self.invitation.utilisee_le is not None and self._est_membre()

    def _bloqueurs(self) -> list[str]:
        invitation = self.invitation
        if invitation is None or not invitation.est_valide():
            return ["Cette invitation est inconnue, expirée, révoquée ou déjà utilisée."]
        bloqueurs = []
        if normaliser(self.auteur.email) != invitation.email and normaliser(self.auteur.get_username()) != invitation.email:
            bloqueurs.append("Cette invitation est destinée à une autre adresse que celle de votre compte.")
        if self._est_membre():
            bloqueurs.append("Vous êtes déjà membre de cette organisation.")
        if invitation.role not in {r.value for r in INVITABLE_ROLES}:
            bloqueurs.append("Le rôle de cette invitation n'est pas un rôle qu'une invitation peut accorder.")
        if invitation.invite_par is None or not droits.peut_dans(invitation.invite_par, self.organisation):
            bloqueurs.append("L'invitation a été émise par une personne qui n'a plus le droit d'inviter dans cette organisation.")
        places = offres.blocage_de_places(self.organisation)
        if places:
            bloqueurs.append(places)
        return bloqueurs

    def _decrire(self) -> dict:
        invitation, nom = self.invitation, (self.organisation.nom if self.organisation else "organisation inconnue")
        role = Role(invitation.role).label if invitation and invitation.role in Role.values else "—"
        droits_accordes = sorted(permissions_du_role_systeme(invitation.role)) if invitation else []
        return {
            "type_actuel": None, "type_futur": self.organisation.type_compte if self.organisation else None,
            "situation_actuelle": ("Votre compte reste individuel, avec ses propres agences et données.",),
            "situation_future": (f"Vous devenez membre de « {nom} » avec le rôle « {role} »", "Vos agences actuelles restent disponibles (sélecteur « Mes agences »)."),
            "fonctionnalites": ("Accès aux données de l'organisation selon votre rôle : " + (", ".join(droits_accordes) or "aucun droit"),),
            "limitations": ("Aucun droit d'administration : seul un gérant de l'organisation peut vous promouvoir, avec un motif journalisé.",),
            "consequences_donnees": ("Vos données personnelles ne sont pas partagées avec l'organisation.", "Rien n'est copié ni supprimé."),
            "actions_necessaires": ("Vérifier que l'invitation est bien celle que vous attendez, puis confirmer.",)}

    def _muter(self) -> Mutation:
        avant = {"agences": list(Membre.objects.filter(user=self.auteur).order_by("organisation_id").values_list("organisation_id", flat=True))}
        try:
            adhesion, _ = accepter_pour_compte_existant(self.jeton, self.auteur)
        except (InvitationInvalideError, AutreAdresseError) as refus:
            raise TransformationRefuseeError(["Cette invitation n'est plus utilisable avec ce compte."]) from refus
        apres = {"agences": avant["agences"] + [self.organisation.pk], "organisation_id": self.organisation.pk, "role": adhesion.role, "invitation_id": self.invitation.pk}
        return Mutation(avant=avant, apres=apres, organisation=self.organisation, cible=self.auteur, cle=f"{self.scenario}:{self.invitation.pk}")
