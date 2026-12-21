"""Squelette commun des transformations : `planifier()` (lecture seule) puis `appliquer()` (une transaction atomique, verrouillée, idempotente, journalisée).

Chaque scénario est une sous-classe distincte qui fournit SES règles : autorisation, bloqueurs, description, mutation. Ce module ne contient aucune règle métier.
"""
from dataclasses import dataclass, field

from django.db import transaction

from comptes import offres
from comptes.erreurs import TransformationNonAutoriseeError, TransformationRefuseeError
from comptes.models import EvenementCompte
from core.scope import verrouiller_agence

TAILLE_MAX_MOTIF = 200


@dataclass(frozen=True)
class PlanTransformation:
    """Ce que verra la personne avant de confirmer. Aucune écriture n'a eu lieu pour le produire."""

    scenario: str
    titre: str
    possible: bool
    type_actuel: str | None = None
    type_futur: str | None = None
    situation_actuelle: tuple[str, ...] = ()
    situation_future: tuple[str, ...] = ()
    fonctionnalites: tuple[str, ...] = ()
    limitations: tuple[str, ...] = ()
    consequences_donnees: tuple[str, ...] = ()
    cout: str = offres.COUT
    actions_necessaires: tuple[str, ...] = ()
    bloqueurs: tuple[str, ...] = ()


@dataclass(frozen=True)
class Mutation:
    """Ce que `_muter` a changé : état avant/après (JSON), agence concernée, personne visée, clé d'idempotence éventuelle."""

    avant: dict
    apres: dict
    organisation: object
    cible: object = None
    cle: str = ""
    organisation_resultat: object = None     # agence à présenter à la personne si elle diffère de celle du journal (agence créée)


@dataclass(frozen=True)
class ResultatTransformation:
    scenario: str
    deja_applique: bool
    organisation: object
    evenement: EvenementCompte | None = None
    details: dict = field(default_factory=dict)


class Transformation:
    scenario = ""
    titre = ""
    motif_obligatoire = False

    def __init__(self, *, auteur, organisation):
        self.auteur = auteur
        self.organisation = organisation

    # --- à fournir par chaque scénario -------------------------------------------------------------------------------------------
    def _refus_autorisation(self) -> str | None:
        raise NotImplementedError

    def _bloqueurs(self) -> list[str]:
        raise NotImplementedError

    def _deja_applique(self) -> bool:
        raise NotImplementedError

    def _decrire(self) -> dict:
        raise NotImplementedError

    def _muter(self) -> Mutation:
        raise NotImplementedError

    # --- points d'extension facultatifs --------------------------------------------------------------------------------------------
    def _verrouiller(self) -> None:
        self.organisation = verrouiller_agence(self.organisation)

    def _resultat_deja_applique(self) -> ResultatTransformation:
        return ResultatTransformation(self.scenario, True, self.organisation)

    # --- API publique ---------------------------------------------------------------------------------------------------------------
    def planifier(self) -> PlanTransformation:
        """Situation actuelle et future, conséquences et bloqueurs. N'écrit rien."""
        bloqueurs = []
        refus = self._refus_autorisation()
        if refus:
            bloqueurs.append(refus)
        elif not self._deja_applique():
            bloqueurs.extend(self._bloqueurs())
        return PlanTransformation(scenario=self.scenario, titre=self.titre, possible=not bloqueurs, bloqueurs=tuple(bloqueurs), **self._decrire())

    def appliquer(self, *, motif: str = "") -> ResultatTransformation:
        motif = (motif or "").strip()
        with transaction.atomic():
            self._verrouiller()
            refus = self._refus_autorisation()
            if refus:
                raise TransformationNonAutoriseeError(refus)
            if self._deja_applique():
                return self._resultat_deja_applique()
            bloqueurs = self._bloqueurs()
            if self.motif_obligatoire and not motif:
                bloqueurs.append("Un motif est obligatoire pour cette transformation.")
            if len(motif) > TAILLE_MAX_MOTIF:
                bloqueurs.append(f"Le motif ne peut pas dépasser {TAILLE_MAX_MOTIF} caractères.")
            if bloqueurs:
                raise TransformationRefuseeError(bloqueurs)
            mutation = self._muter()
            evenement = EvenementCompte.objects.create(
                scenario=self.scenario, organisation=mutation.organisation, auteur=self.auteur, auteur_identifiant=self.auteur.pk,
                cible=mutation.cible, motif=motif, avant=mutation.avant, apres=mutation.apres, cle=mutation.cle)
            return ResultatTransformation(self.scenario, False, mutation.organisation_resultat or mutation.organisation, evenement)
