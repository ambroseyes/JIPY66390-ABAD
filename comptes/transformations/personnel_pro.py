"""Personnel → professionnel : l'agence personnelle est configurée comme agence professionnelle, ou une agence professionnelle vide est créée à côté.

Rien n'est copié ni partagé automatiquement : le périmètre est CHOISI (`tout_conserver` ou `nouvelle_agence`). Dans les deux cas, personne d'autre que son titulaire n'obtient l'accès.
"""
from django.db import transaction

from comptes import offres, profil as profil_pro
from comptes.base import Mutation, ResultatTransformation
from comptes.models import EvenementCompte
from comptes.transformations.type_compte import TransformationDeType, instantane_agence
from core.models import Membre, Organisation, Role, TypeCompte

PERIMETRE_TOUT_CONSERVER = "tout_conserver"
PERIMETRE_NOUVELLE_AGENCE = "nouvelle_agence"
PERIMETRES = {
    PERIMETRE_TOUT_CONSERVER: "Mon agence personnelle devient mon agence professionnelle : toutes mes données y restent, visibles de moi seul tant que je n'invite personne.",
    PERIMETRE_NOUVELLE_AGENCE: "Je crée une agence professionnelle vide : mes données personnelles restent dans mon agence personnelle, rien n'est transféré.",
}


class PersonnelVersProfessionnel(TransformationDeType):
    scenario = "personnel_vers_professionnel"
    titre = "Passer à un compte professionnel"
    source, cible = TypeCompte.PERSONNEL, TypeCompte.PROFESSIONNEL
    fonctionnalites = ("Agence configurée (raison sociale, activité, coordonnées professionnelles).", "Possibilité d'inviter des collaborateurs une fois le compte équipe activé.")
    limitations = ("Pas encore de membres : pour travailler à plusieurs, passez ensuite au compte équipe.",)

    def __init__(self, *, auteur, organisation, profil=None, perimetre=""):
        super().__init__(auteur=auteur, organisation=organisation)
        self.profil = profil_pro.nettoyer(profil)
        self.perimetre = perimetre

    def _cle(self) -> str:
        return f"{self.scenario}:{self.organisation.pk}:{PERIMETRE_NOUVELLE_AGENCE}"

    def _deja_applique(self) -> bool:
        if self.perimetre == PERIMETRE_NOUVELLE_AGENCE:
            return EvenementCompte.objects.filter(cle=self._cle()).exists()
        return self.perimetre == PERIMETRE_TOUT_CONSERVER and self.organisation.type_compte == self.cible

    def _resultat_deja_applique(self) -> ResultatTransformation:
        if self.perimetre != PERIMETRE_NOUVELLE_AGENCE:
            return super()._resultat_deja_applique()
        evenement = EvenementCompte.objects.get(cle=self._cle())
        return ResultatTransformation(self.scenario, True, Organisation.objects.get(pk=evenement.apres["organisation_creee_id"]), evenement)

    def _bloqueurs_propres(self) -> list[str]:
        bloqueurs = profil_pro.erreurs(self.profil)
        if self.perimetre not in PERIMETRES:
            bloqueurs.append("Choisissez explicitement le périmètre de vos données : conserver tout dans cette agence, ou créer une agence professionnelle vide.")
        return bloqueurs

    def _bloqueurs(self) -> list[str]:
        if self.perimetre == PERIMETRE_NOUVELLE_AGENCE and self.organisation.type_compte == self.source:
            return self._bloqueurs_propres()       # la nouvelle agence naît « professionnelle » : l'offre de l'agence personnelle n'est pas en cause
        return super()._bloqueurs()

    def _actions_necessaires(self) -> tuple[str, ...]:
        return ("Renseigner la raison sociale (obligatoire), puis le SIRET, l'activité et les coordonnées si vous les avez.", "Choisir le périmètre de vos données.")

    def _decrire(self) -> dict:
        base = super()._decrire()
        base["consequences_donnees"] = (PERIMETRES.get(self.perimetre, "Le périmètre de vos données reste à choisir : rien n'est partagé tant que vous ne l'avez pas fait."), *base["consequences_donnees"])
        return base

    def _muter(self) -> Mutation:
        if self.perimetre == PERIMETRE_NOUVELLE_AGENCE:
            return self._creer_agence_professionnelle()
        avant = {**instantane_agence(self.organisation), "profil": profil_pro.instantane(self.organisation)}
        self.organisation.type_compte, self.organisation.nom = self.cible, self.profil["raison_sociale"]
        self.organisation.save(update_fields=["type_compte", "nom"])
        profil_pro.enregistrer(self.organisation, self.profil)
        return Mutation(avant=avant, apres={**instantane_agence(self.organisation), "profil": self.profil, "perimetre": self.perimetre}, organisation=self.organisation)

    def _creer_agence_professionnelle(self) -> Mutation:
        with transaction.atomic():
            nouvelle = Organisation.objects.create(nom=self.profil["raison_sociale"], type_compte=self.cible)
            Membre.objects.create(user=self.auteur, organisation=nouvelle, role=Role.GERANT)
            profil_pro.enregistrer(nouvelle, self.profil)
        return Mutation(avant=instantane_agence(self.organisation),
                        apres={**instantane_agence(nouvelle), "organisation_creee_id": nouvelle.pk, "profil": self.profil, "perimetre": self.perimetre},
                        organisation=self.organisation, cle=self._cle(), organisation_resultat=nouvelle)
