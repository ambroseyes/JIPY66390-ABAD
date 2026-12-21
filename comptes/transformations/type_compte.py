"""Socle des trois changements de TYPE de compte d'une agence (personnel → professionnel → équipe → entreprise) : seul l'attribut de l'agence change."""
from comptes import droits, offres
from comptes.base import Mutation, Transformation
from core.models import Membre, TypeCompte


def instantane_agence(organisation) -> dict:
    return {"organisation_id": organisation.pk, "nom": organisation.nom, "type_compte": organisation.type_compte,
            "nb_membres": Membre.objects.filter(organisation=organisation).count()}


class TransformationDeType(Transformation):
    source: str = ""
    cible: str = ""
    fonctionnalites: tuple[str, ...] = ()
    limitations: tuple[str, ...] = ()

    def _refus_autorisation(self) -> str | None:
        if self.organisation is None or not droits.est_gerant(self.auteur, self.organisation):
            return "Seul le gérant de l'agence peut changer son type de compte."
        return None

    def _deja_applique(self) -> bool:
        return self.organisation.type_compte == self.cible

    def _bloqueurs(self) -> list[str]:
        bloqueurs = []
        if self.organisation.type_compte != self.source:
            bloqueurs.append(f"Cette transformation part d'un compte « {TypeCompte(self.source).label} » ; l'agence est de type « {self.organisation.get_type_compte_display()} ».")
        offre = offres.blocage_d_offre(self.organisation, self.cible)
        if offre:
            bloqueurs.append(offre)
        return bloqueurs + self._bloqueurs_propres()

    def _bloqueurs_propres(self) -> list[str]:
        return []

    def _actions_necessaires(self) -> tuple[str, ...]:
        return ()

    def _decrire(self) -> dict:
        organisation = self.organisation
        nb = Membre.objects.filter(organisation=organisation).count() if organisation else 0
        return {
            "type_actuel": organisation.type_compte if organisation else None, "type_futur": self.cible,
            "situation_actuelle": (f"Type de compte : {TypeCompte(self.source).label}", f"Membres de l'agence : {nb}"),
            "situation_future": (f"Type de compte : {TypeCompte(self.cible).label}", f"Membres de l'agence : {nb} (inchangés)"),
            "fonctionnalites": self.fonctionnalites, "limitations": self.limitations,
            "consequences_donnees": ("Biens, baux, locataires, propriétaires, transactions, documents et journaux restent inchangés.",
                                  "Les rôles et permissions de chaque membre restent inchangés.", "Un événement immuable trace le changement."),
            "actions_necessaires": self._actions_necessaires()}

    def _modifier(self) -> dict:
        """Écritures propres au scénario ; renvoie des éléments à ajouter à l'état « après »."""
        return {}

    def _muter(self) -> Mutation:
        avant = instantane_agence(self.organisation)
        supplement = self._modifier()
        self.organisation.type_compte = self.cible
        self.organisation.save(update_fields=["type_compte"])
        return Mutation(avant=avant, apres={**instantane_agence(self.organisation), **supplement}, organisation=self.organisation)
