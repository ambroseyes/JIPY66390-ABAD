"""Départ d'une organisation : on quitte SON adhésion, rien d'autre. Données personnelles, autres adhésions et fiches de l'agence restent en place.

Interdit au dernier gérant actif et au propriétaire : ils doivent d'abord transférer la propriété (ou promouvoir un autre gérant).
"""
from comptes import droits
from comptes.base import Mutation, Transformation
from comptes.models import EvenementCompte
from core.models import Membre, Role


class DepartOrganisation(Transformation):
    scenario = "depart_organisation"
    titre = "Quitter l'organisation"

    def _adhesion(self):
        if self.organisation is None or self.auteur is None:
            return None
        return Membre.objects.filter(user=self.auteur, organisation=self.organisation).first()

    def _verrouiller(self) -> None:
        super()._verrouiller()
        list(Membre.objects.select_for_update().filter(organisation=self.organisation))        # fige les adhésions : deux départs simultanés ne laissent pas l'agence sans gérant

    def _refus_autorisation(self) -> str | None:
        if self.auteur is None or not getattr(self.auteur, "is_authenticated", False) or self.organisation is None:
            return "Connectez-vous pour quitter une organisation."
        if self._adhesion() is None and not self._deja_applique():
            return "Vous n'êtes pas membre de cette organisation."
        return None

    def _deja_applique(self) -> bool:
        return (self.organisation is not None and self._adhesion() is None
                and EvenementCompte.objects.filter(scenario=self.scenario, organisation=self.organisation, auteur_identifiant=self.auteur.pk).exists())

    def _autres_gerants_actifs(self) -> int:
        return Membre.objects.filter(organisation=self.organisation, role=Role.GERANT, user__is_active=True).exclude(user=self.auteur).count()

    def _bloqueurs(self) -> list[str]:
        adhesion = self._adhesion()
        if adhesion is None:
            return ["Vous n'êtes pas membre de cette organisation."]
        bloqueurs = []
        if droits.proprietaire_de(self.organisation) == self.auteur:
            bloqueurs.append("Vous êtes propriétaire de cette organisation : transférez d'abord la propriété à un autre gérant.")
        elif adhesion.role == Role.GERANT and self._autres_gerants_actifs() == 0:
            bloqueurs.append("Vous êtes le dernier gérant actif : promouvez un autre membre ou transférez la propriété avant de partir.")
        if not Membre.objects.filter(user=self.auteur).exclude(organisation=self.organisation).exists():
            bloqueurs.append("C'est votre seule organisation : un compte garde toujours au moins une agence.")
        return bloqueurs

    def _decrire(self) -> dict:
        adhesion = self._adhesion()
        return {
            "situation_actuelle": (f"Vous êtes membre de « {self.organisation.nom} »" + (f" ({adhesion.get_role_display()})." if adhesion else "."),),
            "situation_future": ("Vous n'êtes plus membre de cette organisation ; vos autres agences restent disponibles.",),
            "limitations": ("Vous perdez l'accès aux fiches de cette organisation ; seule une nouvelle invitation vous le rendrait.",),
            "consequences_donnees": ("Vos données personnelles et vos autres agences ne sont ni déplacées ni supprimées.",
                                     "Les fiches de l'organisation restent à l'organisation.", "Un événement immuable trace le départ."),
            "actions_necessaires": ("Confirmer le départ.",),
        }

    def _muter(self) -> Mutation:
        adhesion = self._adhesion()
        avant = {"role": adhesion.role, "agences": sorted(Membre.objects.filter(user=self.auteur).values_list("organisation_id", flat=True))}
        adhesion.delete()
        apres = {"agences": [i for i in avant["agences"] if i != self.organisation.pk]}
        return Mutation(avant=avant, apres=apres, organisation=self.organisation, cible=self.auteur)
