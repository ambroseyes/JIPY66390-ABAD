"""Résiliation et renouvellement par le gérant ; la suspension reste la décision de l'exploitant (`services.changer_statut`).

Une résiliation n'efface RIEN : l'agence passe en lecture seule (données consultables), l'historique reste intact. Un renouvellement ne simule aucun paiement : il rouvre l'accès,
le règlement éventuel se convient hors plateforme (ou arrive par une notification d'un fournisseur de paiement). Chaque opération est verrouillée, idempotente et journalisée.
"""
import datetime
import logging

from django.db import transaction

from abonnements.models import Abonnement, AbonnementRefuseError, EvenementAbonnement
from core.autorisation import peut
from core.catalogue import EQUIPE_GERER
from core.pannes import traduire_panne_de_base

journal = logging.getLogger(__name__)
panne_de_base = traduire_panne_de_base(AbonnementRefuseError, journal)
LONGUEUR_MAX_MOTIF = 120


def _exiger_gerant(auteur, organisation) -> None:
    if auteur is None or not peut(auteur, EQUIPE_GERER, organisation):
        raise AbonnementRefuseError("Seul un gérant de l'agence peut résilier ou renouveler l'abonnement.")


def _verrouille(organisation) -> Abonnement:
    abonnement = Abonnement.objects.select_for_update().filter(organisation=organisation).first()
    if abonnement is None:
        raise AbonnementRefuseError("Cette agence n'a pas d'abonnement.")
    return abonnement


@panne_de_base
def resilier(organisation, auteur, motif: str, aujourd_hui: datetime.date) -> Abonnement:
    _exiger_gerant(auteur, organisation)
    motif = ((motif or "").strip() or "résiliation demandée par le gérant")[:LONGUEUR_MAX_MOTIF]
    with transaction.atomic():
        abonnement = _verrouille(organisation)
        if abonnement.statut == Abonnement.RESILIE:
            return abonnement
        EvenementAbonnement.objects.create(abonnement=abonnement, de_statut=abonnement.statut, vers_statut=Abonnement.RESILIE, auteur=auteur,
                                           motif=f"résiliation le {aujourd_hui} : {motif}"[:200])
        abonnement.statut, abonnement.plan_suivant, abonnement.plan_suivant_le = Abonnement.RESILIE, None, None
        abonnement.save(update_fields=["statut", "plan_suivant", "plan_suivant_le"])
        return abonnement


@panne_de_base
def renouveler(organisation, auteur, aujourd_hui: datetime.date) -> Abonnement:
    _exiger_gerant(auteur, organisation)
    with transaction.atomic():
        abonnement = _verrouille(organisation)
        if abonnement.statut == Abonnement.ACTIF:
            return abonnement
        if abonnement.statut != Abonnement.RESILIE:
            raise AbonnementRefuseError("Seul un abonnement résilié se renouvelle ; un abonnement suspendu ou impayé se régularise auprès de l'exploitant.")
        EvenementAbonnement.objects.create(abonnement=abonnement, de_statut=Abonnement.RESILIE, vers_statut=Abonnement.ACTIF, auteur=auteur,
                                           motif=f"renouvellement le {aujourd_hui} : aucun paiement enregistré, règlement à convenir"[:200])
        abonnement.statut = Abonnement.ACTIF
        abonnement.save(update_fields=["statut"])
        return abonnement
