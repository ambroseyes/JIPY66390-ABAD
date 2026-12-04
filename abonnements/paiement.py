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
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Mapping, Protocol

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils.module_loading import import_string

from abonnements.models import Abonnement, AbonnementRefuseError, EvenementAbonnement, PaiementRecu
from core.pannes import traduire_panne_de_base

journal = logging.getLogger(__name__)
panne_de_base = traduire_panne_de_base(AbonnementRefuseError, journal)

TAILLE_MAX_NOTIFICATION = 64 * 1024
LONGUEUR_MAX_REFERENCE = 120
STATUTS_ACTIVABLES_PAR_PAIEMENT = (Abonnement.ESSAI, Abonnement.IMPAYE)      # une suspension ou une résiliation est une décision de l'exploitant


class PaiementRefuseError(AbonnementRefuseError):
    """Notification illisible, non authentifiée ou incohérente. Le message ne contient ni secret ni détail technique."""


@dataclass(frozen=True)
class NotificationPaiement:
    reference: str
    abonnement_id: int
    montant: Decimal
    devise: str


class FournisseurPaiement(Protocol):
    code: str

    def lire_notification(self, corps: bytes, entetes: Mapping[str, str]) -> NotificationPaiement: ...


class FournisseurManuel:
    code = "manuel"

    def lire_notification(self, corps, entetes):
        raise PaiementRefuseError("Ce mode de paiement n'envoie aucune notification : l'exploitant active l'abonnement.")


class FournisseurSigne:
    """JSON `{reference, abonnement_id, montant, devise}` signé par l'en-tête `X-Signature: sha256=<HMAC-SHA256 du corps>` avec le secret partagé."""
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
        except (ValueError, TypeError, KeyError, InvalidOperation):
            raise PaiementRefuseError("Notification illisible.") from None
        if not reference or len(reference) > LONGUEUR_MAX_REFERENCE or len(devise) != 3 or not montant.is_finite() or montant <= 0:
            raise PaiementRefuseError("Notification incohérente.")
        return NotificationPaiement(reference, abonnement_id, montant, devise)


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


@panne_de_base
def confirmer_paiement(notification: NotificationPaiement, code_fournisseur: str) -> PaiementRecu:
    """Enregistre le paiement et active l'abonnement (essai ou impayé). Idempotent : un paiement déjà reçu ne change rien et n'ajoute aucun événement."""
    with transaction.atomic():
        abonnement = Abonnement.objects.select_for_update().filter(pk=notification.abonnement_id).first()
        if abonnement is None:
            raise PaiementRefuseError("Abonnement introuvable.")
        deja = PaiementRecu.objects.filter(fournisseur=code_fournisseur, reference=notification.reference).first()
        if deja is not None:
            return deja
        try:
            with transaction.atomic():
                paiement = PaiementRecu.objects.create(fournisseur=code_fournisseur, reference=notification.reference, abonnement=abonnement,
                                                       montant=notification.montant, devise=notification.devise)
        except IntegrityError:
            return PaiementRecu.objects.get(fournisseur=code_fournisseur, reference=notification.reference)
        if abonnement.statut in STATUTS_ACTIVABLES_PAR_PAIEMENT:
            EvenementAbonnement.objects.create(abonnement=abonnement, de_statut=abonnement.statut, vers_statut=Abonnement.ACTIF,
                                               motif=f"paiement {code_fournisseur} {notification.reference}"[:200], auteur=None)
            abonnement.statut = Abonnement.ACTIF
            abonnement.save(update_fields=["statut"])
        else:
            journal.warning("paiement reçu pour un abonnement %s (%s) : statut inchangé, décision de l'exploitant", abonnement.pk, abonnement.statut)
        return paiement
