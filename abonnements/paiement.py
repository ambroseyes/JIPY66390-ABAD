"""Systèmes de paiement interchangeables (D-SAAS-1, décision du 2026-12-02) : on peut en brancher plusieurs, sans en figer un seul.

Un FOURNISSEUR sait une seule chose : lire ET AUTHENTIFIER une notification de paiement reçue de l'extérieur. La CONFIRMATION est commune et idempotente :
un même paiement reçu deux fois n'active qu'une fois. Les fournisseurs actifs se déclarent dans `ABONNEMENTS_FOURNISSEURS` (liste de chemins `module.Classe`) ;
aucune clé de prestataire n'est écrite dans le code (le secret du fournisseur signé vient de `ABONNEMENTS_WEBHOOK_SECRET`).

Fournisseurs fournis : `manuel` (virement, chèque : aucune notification, l'exploitant change le statut) et `signe` (JSON signé HMAC-SHA256 : n'importe quel
système, ou un petit pont vers lui, peut y envoyer ses paiements). Un adaptateur propre à un prestataire = une classe de plus, sans toucher au reste.
"""
import hashlib
import hmac
import json
import logging
import math
import time
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Mapping, Protocol

from django.conf import settings
from django.db import DatabaseError, IntegrityError, transaction
from django.utils.module_loading import import_string

from abonnements.models import Abonnement, AbonnementRefuseError, EvenementAbonnement, NotificationRefusee, PaiementRecu
from core.pannes import traduire_panne_de_base

journal = logging.getLogger(__name__)
panne_de_base = traduire_panne_de_base(AbonnementRefuseError, journal)

TAILLE_MAX_NOTIFICATION = 64 * 1024
LONGUEUR_MAX_REFERENCE = 120
TOLERANCE_HORLOGE_DEFAUT = 300       # secondes : fenêtre anti-rejeu d'une notification signée (réglage `ABONNEMENTS_WEBHOOK_TOLERANCE_SECONDES`)
DEVISE_DEFAUT = "EUR"             # devise attendue (réglage `ABONNEMENTS_DEVISE`)
STATUTS_ACTIVABLES_PAR_PAIEMENT = (Abonnement.ESSAI, Abonnement.IMPAYE)      # une suspension ou une résiliation est une décision de l'exploitant


class PaiementRefuseError(AbonnementRefuseError):
    """Notification illisible, non authentifiée ou incohérente. Le message ne contient ni secret ni détail technique.

    `motif` : renseigné quand la notification était authentifiée et refusée pour son contenu ; elle est alors consignée (`NotificationRefusee`).
    """
    motif = ""

    def __init__(self, message="", motif=""):
        super().__init__(message)
        self.motif = motif


@dataclass(frozen=True)
class NotificationPaiement:
    reference: str
    abonnement_id: int
    montant: Decimal
    devise: str
    emis_le: int | None = None       # horodatage signé du fournisseur (secondes) ; vérifié par le fournisseur, jamais par le navigateur


class FournisseurPaiement(Protocol):
    code: str

    def lire_notification(self, corps: bytes, entetes: Mapping[str, str]) -> NotificationPaiement: ...


class FournisseurManuel:
    code = "manuel"

    def lire_notification(self, corps, entetes):
        raise PaiementRefuseError("Ce mode de paiement n'envoie aucune notification : l'exploitant active l'abonnement.")


def _horodatage_valide(valeur) -> int:
    """Horodatage entier (secondes) dans la fenêtre anti-rejeu, sinon refus : une notification signée mais périmée ou datée du futur est rejouée ou forgée."""
    if isinstance(valeur, bool) or not isinstance(valeur, (int, float)) or not math.isfinite(valeur):
        raise PaiementRefuseError("Notification incohérente.")
    tolerance = getattr(settings, "ABONNEMENTS_WEBHOOK_TOLERANCE_SECONDES", TOLERANCE_HORLOGE_DEFAUT)
    if abs(time.time() - valeur) > tolerance:
        raise PaiementRefuseError("Notification périmée.")
    return int(valeur)


class FournisseurSigne:
    """JSON `{reference, abonnement_id, montant, devise, emis_le}` (`emis_le` : secondes epoch, obligatoire, dans la fenêtre anti-rejeu) signé par l'en-tête `X-Signature: sha256=<HMAC-SHA256 du corps>` avec le secret partagé."""
    code = "signe"

    def lire_notification(self, corps, entetes):
        secret = getattr(settings, "ABONNEMENTS_WEBHOOK_SECRET", "")
        if not secret:
            raise PaiementRefuseError("Notification refusée.")
        recu = (entetes.get("X-Signature") or "").removeprefix("sha256=")
        attendu = hmac.new(secret.encode(), corps, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(recu.encode(), attendu.encode()):
            raise PaiementRefuseError("Notification refusée.")
        try:
            donnees = json.loads(corps)
            reference = str(donnees["reference"] or "").strip()
            devise = str(donnees["devise"] or "").strip().upper()
            montant = Decimal(str(donnees["montant"]))
            abonnement_id = int(donnees["abonnement_id"])
            emis_le = _horodatage_valide(donnees["emis_le"])
        except (ValueError, TypeError, KeyError, InvalidOperation, AttributeError, OverflowError):
            raise PaiementRefuseError("Notification illisible.") from None
        if not reference or len(reference) > LONGUEUR_MAX_REFERENCE or len(devise) != 3 or not montant.is_finite() or montant <= 0:
            raise PaiementRefuseError("Notification incohérente.")
        return NotificationPaiement(reference, abonnement_id, montant, devise, emis_le)


def fournisseurs_disponibles() -> dict:
    """Les fournisseurs déclarés dans les réglages, par code. Une configuration erronée est refusée avec un message clair, jamais une trace."""
    resultat = {}
    for chemin in getattr(settings, "ABONNEMENTS_FOURNISSEURS", []):
        try:
            instance = import_string(chemin)()
            resultat[instance.code] = instance
        except (ImportError, TypeError, AttributeError):
            raise PaiementRefuseError("Fournisseur de paiement : configuration invalide.") from None
    return resultat


def fournisseur(code: str):
    return fournisseurs_disponibles()[code]


def _rejeu_identique(paiement: PaiementRecu, notification: NotificationPaiement) -> PaiementRecu:
    """Un identifiant d'événement déjà traité ne se rejoue que pour le MÊME paiement : même abonnement, même montant, même devise."""
    if (paiement.abonnement_id, paiement.montant, paiement.devise) != (notification.abonnement_id, notification.montant, notification.devise):
        raise PaiementRefuseError("Référence déjà utilisée pour un autre paiement.", NotificationRefusee.REJEU)
    return paiement


def _exiger_montant_et_devise_attendus(abonnement: Abonnement, notification: NotificationPaiement) -> None:
    """Le montant attendu vient du plan de l'abonnement, côté serveur : jamais de la notification. Refus par défaut en cas de différence."""
    devise = getattr(settings, "ABONNEMENTS_DEVISE", DEVISE_DEFAUT)
    if notification.devise != devise:
        raise PaiementRefuseError("Devise inattendue.", NotificationRefusee.DEVISE)
    if notification.montant != abonnement.plan.prix_mensuel:
        raise PaiementRefuseError("Montant inattendu.", NotificationRefusee.MONTANT)


def _consigner_refus(notification: NotificationPaiement, code_fournisseur: str, motif: str) -> None:
    """Trace persistante, HORS de la transaction annulée par le refus. Une panne d'écriture est journalisée : elle ne masque jamais le refus."""
    try:
        NotificationRefusee.objects.create(fournisseur=code_fournisseur, reference=notification.reference[:LONGUEUR_MAX_REFERENCE],
                                           abonnement_id=notification.abonnement_id, montant=notification.montant,
                                           devise=notification.devise, motif=motif)
    except (DatabaseError, ValueError, ArithmeticError):      # montant démesuré pour la colonne, base indisponible : le refus reste un refus
        journal.exception("trace d'une notification refusée impossible (%s)", motif)


@panne_de_base
def confirmer_paiement(notification: NotificationPaiement, code_fournisseur: str) -> PaiementRecu:
    """Refus par défaut ; un refus de contenu d'une notification authentifiée est consigné (`NotificationRefusee`) puis relevé à l'appelant."""
    try:
        return _confirmer(notification, code_fournisseur)
    except PaiementRefuseError as refus:
        if refus.motif:
            _consigner_refus(notification, code_fournisseur, refus.motif)
        raise


def _confirmer(notification: NotificationPaiement, code_fournisseur: str) -> PaiementRecu:
    """Enregistre le paiement et active l'abonnement (essai ou impayé). Idempotent : un paiement déjà reçu ne change rien et n'ajoute aucun événement."""
    with transaction.atomic():
        abonnement = Abonnement.objects.select_for_update().filter(pk=notification.abonnement_id).first()
        if abonnement is None:
            raise PaiementRefuseError("Abonnement introuvable.", NotificationRefusee.INCONNU)
        deja = PaiementRecu.objects.filter(fournisseur=code_fournisseur, reference=notification.reference).first()
        if deja is not None:
            return _rejeu_identique(deja, notification)
        _exiger_montant_et_devise_attendus(abonnement, notification)
        try:
            with transaction.atomic():
                paiement = PaiementRecu.objects.create(fournisseur=code_fournisseur, reference=notification.reference, abonnement=abonnement,
                                                       montant=notification.montant, devise=notification.devise)
        except IntegrityError:
            return _rejeu_identique(PaiementRecu.objects.get(fournisseur=code_fournisseur, reference=notification.reference), notification)
        if abonnement.statut in STATUTS_ACTIVABLES_PAR_PAIEMENT:
            EvenementAbonnement.objects.create(abonnement=abonnement, de_statut=abonnement.statut, vers_statut=Abonnement.ACTIF,
                                               motif=f"paiement {code_fournisseur} {notification.reference}"[:200], auteur=None)
            abonnement.statut = Abonnement.ACTIF
            abonnement.save(update_fields=["statut"])
        else:
            journal.warning("paiement reçu pour un abonnement %s (%s) : statut inchangé, décision de l'exploitant", abonnement.pk, abonnement.statut)
        return paiement
