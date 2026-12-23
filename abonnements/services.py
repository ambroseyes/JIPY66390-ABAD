"""Souscrire un essai, changer de statut (exploitant), calculer l'accès, vérifier un quota. Lecture et écriture atomiques, refus lisibles.

Politique d'accès (décision du 2026-12-02, D-SAAS-2) : essai par défaut de 45 jours pour TOUTES les agences ; essai en cours, actif et impayé (délai de grâce à
définir) = complet ; suspendu et résilié = lecture seule (décision du 2026-12-21 pour le résilié) ; essai terminé = FERMÉ (402). Les données ne sont JAMAIS modifiées ni supprimées par ce changement d'accès :
une réactivation par l'exploitant rend tout. Sans abonnement : essai implicite de 45 jours, compté depuis la date la plus récente entre la création de l'agence et le début
de la politique (`ABONNEMENTS_ESSAI_DEPUIS`), pour qu'aucune agence existante ne soit fermée le jour du déploiement.
"""
import datetime
import logging

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from abonnements.compteurs import compteur_de
from abonnements.models import Abonnement, AbonnementRefuseError, EvenementAbonnement, Plan, QuotaPlan
from core.pannes import traduire_panne_de_base
from core.politiques import InvitationRefuseeError

__all__ = ["AbonnementRefuseError", "QuotaDepasseError", "souscrire_essai", "changer_statut", "acces", "fonctionnalite_active",
           "verifier_quota", "garde_invitation", "date_du_jour", "verifier_depot", "verifier_stockage"]

journal = logging.getLogger(__name__)
panne_de_base = traduire_panne_de_base(AbonnementRefuseError, journal)

ESSAI_JOURS_PAR_DEFAUT = 45
DELAI_GRACE_IMPAYE_JOURS = 15       # proposition adoptée (D-SAAS-1) : après un impayé, 15 jours d'accès complet, puis lecture seule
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


def date_du_jour() -> datetime.date:
    return timezone.localdate()


def _appliquer_transition(abonnement_pk) -> Abonnement:
    """Fait entrer en vigueur la descente de formule planifiée, une fois le préavis écoulé. Idempotent, verrouillé ; aucune donnée métier n'est touchée."""
    with transaction.atomic():
        abonnement = Abonnement.objects.select_for_update(of=("self",)).select_related("plan", "plan_suivant").get(pk=abonnement_pk)
        if abonnement.plan_suivant_id is None or abonnement.plan_suivant_le > date_du_jour():
            return abonnement
        EvenementAbonnement.objects.create(abonnement=abonnement, de_statut=abonnement.statut, vers_statut=abonnement.statut, auteur=None,
                                           motif=f"fin du préavis : formule {abonnement.plan.code} → {abonnement.plan_suivant.code}"[:200])
        abonnement.plan, abonnement.plan_suivant, abonnement.plan_suivant_le = abonnement.plan_suivant, None, None
        abonnement.save(update_fields=["plan", "plan_suivant", "plan_suivant_le"])
        return abonnement


def _abonnement(organisation):
    abonnement = Abonnement.objects.select_related("plan").filter(organisation=organisation).first()
    if abonnement is not None and abonnement.plan_suivant_le is not None and abonnement.plan_suivant_le <= date_du_jour():
        return _appliquer_transition(abonnement.pk)
    return abonnement


def _niveau_essai_implicite(cree_le, aujourd_hui: datetime.date) -> str:
    """Agence sans abonnement : essai de 45 jours depuis la date la plus récente entre sa création et le début de la politique. Date inconnue : on ne ferme rien."""
    if cree_le is None:
        return COMPLET
    creation = timezone.localtime(cree_le).date() if isinstance(cree_le, datetime.datetime) else cree_le
    debut = max(creation, settings.ABONNEMENTS_ESSAI_DEPUIS)
    return COMPLET if aujourd_hui <= debut + datetime.timedelta(days=ESSAI_JOURS_PAR_DEFAUT) else BLOQUE


def niveau_d_acces(abonnement, aujourd_hui: datetime.date, cree_le=None, impaye_depuis: datetime.date | None = None) -> str:
    if abonnement is None:
        return _niveau_essai_implicite(cree_le, aujourd_hui)
    if abonnement.statut in (Abonnement.RESILIE, Abonnement.SUSPENDU):
        return LECTURE          # résilié ou suspendu : lecture seule, les données restent consultables et exportables (jamais supprimées)
    if abonnement.statut == Abonnement.ESSAI and abonnement.essai_fin is not None and aujourd_hui > abonnement.essai_fin:
        return BLOQUE
    if (abonnement.statut == Abonnement.IMPAYE and impaye_depuis is not None
            and aujourd_hui > impaye_depuis + datetime.timedelta(days=DELAI_GRACE_IMPAYE_JOURS)):
        return LECTURE
    return COMPLET


def impaye_depuis(abonnement):
    """Date du passage à « impayé » (le dernier événement), ou None si elle n'est pas connue : sans preuve, on ne restreint rien."""
    if abonnement is None or abonnement.statut != Abonnement.IMPAYE:
        return None
    evenement = EvenementAbonnement.objects.filter(abonnement=abonnement, vers_statut=Abonnement.IMPAYE).order_by("-pk").first()
    return timezone.localtime(evenement.cree_le).date() if evenement else None


@panne_de_base
def acces(organisation, aujourd_hui: datetime.date) -> str:
    abonnement = _abonnement(organisation)
    return niveau_d_acces(abonnement, aujourd_hui, cree_le=organisation.cree_le, impaye_depuis=impaye_depuis(abonnement))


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


def verifier_depot(organisation, octets: int) -> None:
    """Un nouveau document de `octets` octets : refuse si le quota de documents ou de stockage (Mo, arrondi au Mo supérieur) serait dépassé. Lecture et téléchargement ne sont jamais concernés."""
    if organisation is None:
        return
    verifier_quota(organisation, "documents", en_plus=1)
    verifier_quota(organisation, "stockage_mo", en_plus=-(-octets // (1024 * 1024)))


def verifier_stockage(organisation, octets: int) -> None:
    """Un envoi de `octets` octets qui n'est pas un « document » (dépôt de bail, photo d'état des lieux) : seul le quota de stockage (Mo) s'applique."""
    if organisation is None:
        return
    verifier_quota(organisation, "stockage_mo", en_plus=-(-octets // (1024 * 1024)))


def garde_invitation(organisation) -> None:
    try:
        verifier_quota(organisation, "utilisateurs", en_plus=1)
    except QuotaDepasseError as refus:
        raise InvitationRefuseeError(str(refus)) from refus
