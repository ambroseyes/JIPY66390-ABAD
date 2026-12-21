"""Membre → administrateur (gérant) : réservé à un gérant autorisé de la MÊME agence, avec motif obligatoire, journalisé. Un rattachement ne le fait jamais."""
from comptes import droits
from comptes.base import Mutation, Transformation
from core import members
from core.catalogue import permissions_du_role_systeme
from core.models import Membre, Role


class PromotionAdministrateur(Transformation):
    scenario = "membre_vers_administrateur"
    titre = "Promouvoir un membre administrateur"
    motif_obligatoire = True

    def __init__(self, *, auteur, organisation, cible):
        super().__init__(auteur=auteur, organisation=organisation)
        self.cible = cible

    def _adhesion(self):
        return Membre.objects.filter(user=self.cible, organisation=self.organisation).first()

    def _refus_autorisation(self) -> str | None:
        if self.organisation is None or not droits.est_gerant(self.auteur, self.organisation):
            return "Seul un gérant de l'agence peut promouvoir un membre administrateur."
        return None

    def _deja_applique(self) -> bool:
        adhesion = self._adhesion()
        return adhesion is not None and adhesion.role == Role.GERANT and adhesion.role_agence_id is None

    def _bloqueurs(self) -> list[str]:
        adhesion = self._adhesion()
        if adhesion is None:
            return ["Cette personne n'est pas membre de l'agence."]
        return [] if adhesion.user.is_active else ["Le compte de cette personne est désactivé."]

    def _decrire(self) -> dict:
        adhesion = self._adhesion()
        actuel = adhesion.get_role_display() if adhesion else "—"
        return {
            "situation_actuelle": (f"Rôle actuel : {actuel}",), "situation_future": ("Rôle futur : Gérant",),
            "fonctionnalites": ("Droits du gérant : " + ", ".join(sorted(permissions_du_role_systeme(Role.GERANT))),),
            "limitations": ("Un gérant peut à son tour gérer l'équipe, valider les tâches sensibles et clôturer la comptabilité.",),
            "consequences_donnees": ("Aucune donnée n'est modifiée ; seul le rôle de cette personne change.", "Un événement immuable trace la promotion et son motif."),
            "actions_necessaires": ("Indiquer le motif de la promotion.",)}

    def _muter(self) -> Mutation:
        adhesion = Membre.objects.select_for_update().get(pk=self._adhesion().pk)
        avant = {"role": adhesion.role, "role_agence_id": adhesion.role_agence_id}
        members.changer_role(adhesion.pk, Role.GERANT)        # efface aussi le rôle d'agence : ce sont les droits du gérant qui s'appliquent
        return Mutation(avant=avant, apres={"role": Role.GERANT, "role_agence_id": None}, organisation=self.organisation, cible=self.cible)
