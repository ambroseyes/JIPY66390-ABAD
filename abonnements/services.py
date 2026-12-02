"""Souscrire un essai, changer de statut (exploitant), calculer l'accès, vérifier un quota. Lecture et écriture atomiques, refus lisibles.

Politique d'accès : actif et impayé (délai de grâce à définir) = complet ; essai en cours = complet ; essai expiré et suspendu = lecture seule ;
résilié = bloqué. Les données ne sont JAMAIS modifiées par ce changement d'accès. Sans abonnement : accès complet (agences existantes).
"""
import datetime
import logging

from django.db import transaction

from abonnements.compteurs import compteur_de
from abonnements.models import Abonnement, AbonnementRefuseError, EvenementAbonnement, Plan, QuotaPlan
from core.pannes import traduire_panne_de_base
from core.politiques import InvitationRefuseeError

__all__ = ["AbonnementRefuseError", "QuotaDepasseError", "souscrire_essai", "changer_statut", "acces", "fonctionnalite_active",
           "verifier_quota", "garde_invitation"]

journal = logging.getLogger(__name__)
panne_de_base = traduire_panne_de_base(AbonnementRefuseError, journal)

COMPLET, LECTURE, BLOQUE = "complet", "lecture", "bloque"
TRANSITIONS = {
    Abonnement.ESSAI: {Abonnement.ACTIF, Abonnement.SUSPENDU, Abonnement.RESILIE},
    Abonnement.ACTIF: {Abonnement.IMPAYE, Abonnement.SUSPENDU, Abonnement.RESILIE},
    Abonnement.IMPAYE: {Abonnement.ACTIF, Abonnement.SUSPENDU, Abonnement.RESILIE},
    Abonnement.SUSPENDU: {Abonnement.ACTIF, Abonnement.RESILIE},
    Abonnement.RESILIE: set(),
}


class QuotaDepasseError(AbonnementRefuseError):
    """L'ajout dépasserait le quota du plan de l'agence."""


@panne_de_base
def souscrire_essai(organisation, plan: Plan, aujourd_hui: datetime.date) -> Abonnement:
    if not plan.actif:
        raise AbonnementRefuseError("Ce plan n'est plus proposé à la souscription.")
    with transaction.atomic():
        if Abonnement.objects.select_for_update().filter(organisation=organisation).exists():
            raise AbonnementRefuseError("Cette agence a déjà un abonnement.")
        return Abonnement.objects.create(organisation=organisation, plan=plan, statut=Abonnement.ESSAI, debut=aujourd_hui,
                                         essai_fin=aujourd_hui + datetime.timedelta(days=plan.essai_jours))


@panne_de_base
def changer_statut(abonnement_pk, vers: str, auteur, motif) -> Abonnement:
    """Réservé à l'exploitant de la plateforme (superutilisateur) : un client ne change jamais son propre statut."""
    if not getattr(auteur, "is_superuser", False):
        raise AbonnementRefuseError("Seul l'exploitant de la plateforme peut changer le statut d'un abonnement.")
    motif = (motif or "").strip()
    if not motif or len(motif) > 200:
        raise AbonnementRefuseError("Un motif de 1 à 200 caractères est obligatoire.")
    with transaction.atomic():
        abonnement = Abonnement.objects.select_for_update().filter(pk=abonnement_pk).first()
        if abonnement is None:
            raise AbonnementRefuseError("Abonnement introuvable.")
        if vers not in TRANSITIONS.get(abonnement.statut, set()):
            raise AbonnementRefuseError(f"Cette transition de statut n'est pas permise ({abonnement.statut} → {vers}).")
        EvenementAbonnement.objects.create(abonnement=abonnement, de_statut=abonnement.statut, vers_statut=vers, motif=motif, auteur=auteur)
        abonnement.statut = vers
        abonnement.save(update_fields=["statut"])
        return abonnement


def _abonnement(organisation):
    return Abonnement.objects.select_related("plan").filter(organisation=organisation).first()


def niveau_d_acces(abonnement, aujourd_hui: datetime.date) -> str:
    if abonnement is None:
        return COMPLET
    if abonnement.statut == Abonnement.RESILIE:
        return BLOQUE
    if abonnement.statut == Abonnement.SUSPENDU:
        return LECTURE
    if abonnement.statut == Abonnement.ESSAI and abonnement.essai_fin is not None and aujourd_hui > abonnement.essai_fin:
        return LECTURE
    return COMPLET


@panne_de_base
def acces(organisation, aujourd_hui: datetime.date) -> str:
    return niveau_d_acces(_abonnement(organisation), aujourd_hui)


@panne_de_base
def fonctionnalite_active(organisation, code: str) -> bool:
    abonnement = _abonnement(organisation)
    return abonnement is None or abonnement.plan.fonctionnalites.filter(code=code).exists()


@panne_de_base
def verifier_quota(organisation, ressource: str, en_plus: int = 1) -> None:
    """Refuse l'ajout de `en_plus` unités si la consommation actuelle + `en_plus` dépasse la limite du plan."""
    abonnement = _abonnement(organisation)
    if abonnement is None:
        return
    compteur = compteur_de(ressource)
    if compteur is None:
        raise AbonnementRefuseError(f"Aucun compteur n'est enregistré pour la ressource « {ressource} ».")
    quota = QuotaPlan.objects.filter(plan=abonnement.plan, ressource=ressource).first()
    if quota is None:
        return
    if compteur(organisation) + en_plus > quota.limite:
        raise QuotaDepasseError(f"Le quota de {ressource} de votre plan ({quota.limite}) serait dépassé.")


def garde_invitation(organisation) -> None:
    try:
        verifier_quota(organisation, "utilisateurs", en_plus=1)
    except QuotaDepasseError as refus:
        raise InvitationRefuseeError(str(refus)) from refus
