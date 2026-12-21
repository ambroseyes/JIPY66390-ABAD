"""Relance de loyer ASSISTÉE (INV-15) : brouillon uniquement, solde relu avant confirmation, brouillon périmé invalidé, jamais d'envoi autonome.

Niveau d'autonomie : l'action `loyers.relancer` est financière et SANS exécuteur dans le moteur (`core.autonomie`) : son plafond est « assisté », aucun
réglage d'agence ne peut le relever. Le système prépare le texte ; une personne autorisée relit le solde, confirme (qui, quand), puis envoie elle-même
(PDF, e-mail explicite ou marquage manuel). Ce module n'importe aucune fonction d'envoi.

Un brouillon porte le reste à payer sur lequel il a été rédigé. Si, à la confirmation ou à l'envoi, le loyer est soldé, n'est plus en retard ou a un autre
reste à payer, le brouillon est INVALIDÉ (horodaté, motif conservé) : il ne se confirme et ne part plus. Il n'est jamais réécrit en silence.
"""
from datetime import date
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.utils import timezone

from audit.models import Action
from audit.services import record
from core.autonomie import ActionDef, Niveau, Risque, action_de, actions_actuelles, enregistrer_action, niveau_effectif
from core.autorisation import peut
from core.catalogue import DONNEES_ECRIRE
from core.machine import PermissionRefusee
from core.scope import fiches_de_l_agence
from core.services import organisation_de
from md_locative.models import EcheanceLoyer, RelanceLoyer
from md_locative.quittances import euros
from md_locative.relances import NIVEAUX, RelanceImpossibleError, rediger_relance, verifier

ACTION = "loyers.relancer"
MOTIF_MAX = 200


class RelanceAssisteeRefusee(Exception):
    """Le message est montrable tel quel à l'utilisateur."""


def enregistrer_si_absente():
    """Déclare l'action au moteur d'autonomie (appelée au démarrage ; rejouable)."""
    if ACTION not in actions_actuelles():
        enregistrer_action(ActionDef(code=ACTION, libelle="Relancer un loyer impayé", risque=Risque(financier=True), niveau_defaut=Niveau.ASSISTE,
                                     handler=None))


def niveau_autonomie(user):
    """Niveau appliqué à l'agence de `user` : toujours « assisté » (aucun exécuteur)."""
    enregistrer_si_absente()
    return niveau_effectif(organisation_de(user), action_de(ACTION))


def _exiger_ecriture(user):
    if not peut(user, DONNEES_ECRIRE):
        raise PermissionRefusee("Vous n'avez pas le droit de préparer ou de confirmer une relance.")


def motif_de_peremption(relance, echeance, aujourd_hui: date):
    """Pourquoi ce brouillon est périmé (texte montrable), ou None s'il correspond toujours au solde actuel. Lecture seule."""
    if relance.invalidee_le is not None:
        return relance.motif_invalidation or "Ce brouillon a été invalidé."
    if echeance.reste_a_payer <= 0:
        return "Ce loyer n'est plus en retard (il est soldé) : la relance n'a plus lieu d'être."
    if echeance.statut(aujourd_hui) != EcheanceLoyer.STATUT_EN_RETARD:
        return "Ce loyer n'est plus en retard : la relance n'a plus lieu d'être."
    redige = relance.reste_a_la_redaction
    if redige is not None and redige != echeance.reste_a_payer:
        return (f"Le reste à payer a changé depuis la rédaction ({euros(redige)} puis {euros(echeance.reste_a_payer)}) : "
                "le texte ne correspond plus au solde.")[:MOTIF_MAX]
    return None


def controler_et_invalider(relance_pk, aujourd_hui: date):
    """Contrôle le brouillon sous verrou ; s'il est périmé, l'invalide (écriture conservée) et renvoie le motif ; sinon None."""
    with transaction.atomic():
        relance = RelanceLoyer.objects.select_for_update(of=("self",)).get(pk=relance_pk)
        if relance.statut == RelanceLoyer.STATUT_ENVOYEE:
            return None     # l'historique ne s'invalide pas
        echeance = EcheanceLoyer.objects.get(pk=relance.echeance_id)
        motif = motif_de_peremption(relance, echeance, aujourd_hui)
        if motif is not None and relance.invalidee_le is None:
            relance.invalidee_le, relance.motif_invalidation = timezone.now(), motif
            relance.save(update_fields=["invalidee_le", "motif_invalidation"])
            record(Action.RELANCE_LOYER, objet_type="md_locative.relanceloyer", objet_id=relance.pk,
                   details={"operation": "invalidee", "niveau": relance.niveau})
        return motif


def preparer(user, echeance_pk, niveau, aujourd_hui: date):
    """(brouillon, créé) : prépare la relance `niveau` de l'échéance, sur le reste à payer actuel. Déjà préparée : la renvoie, rien n'est dupliqué."""
    _exiger_ecriture(user)
    if niveau not in NIVEAUX:
        raise RelanceAssisteeRefusee("Niveau de relance inconnu.")
    with transaction.atomic():
        try:
            echeance = (fiches_de_l_agence(EcheanceLoyer.objects.select_for_update(of=("self",)), user)
                        .select_related("bail__locataire", "bail__proprietaire").get(pk=echeance_pk))
        except EcheanceLoyer.DoesNotExist:
            raise RelanceAssisteeRefusee("Échéance introuvable.") from None
        existantes = {r.niveau: r for r in echeance.relances.all()}
        if niveau in existantes:
            return existantes[niveau], False
        try:
            verifier(echeance, niveau, aujourd_hui, existantes)
        except RelanceImpossibleError as erreur:
            raise RelanceAssisteeRefusee(str(erreur)) from None
        objet, corps = rediger_relance(echeance, niveau, aujourd_hui)
        try:
            with transaction.atomic():
                relance = RelanceLoyer.objects.create(user=echeance.user, echeance=echeance, niveau=niveau, objet=objet, corps=corps,
                                                      reste_a_la_redaction=echeance.reste_a_payer)
        except IntegrityError:
            raise RelanceAssisteeRefusee(f"La relance {niveau} existe déjà pour ce loyer.") from None
    record(Action.RELANCE_LOYER, objet_type="md_locative.relanceloyer", objet_id=relance.pk,
           details={"operation": "preparee_assistee", "niveau": niveau, "autonomie": Niveau.ASSISTE.value})
    return relance, True


def confirmer(user, relance_pk, aujourd_hui: date, reste_affiche: Decimal | None = None) -> RelanceLoyer:
    """Une personne autorisée confirme le brouillon APRÈS relecture du solde : le reste à payer est relu sous verrou et doit être celui qu'elle a vu."""
    _exiger_ecriture(user)
    try:
        relance = fiches_de_l_agence(RelanceLoyer.objects.all(), user).get(pk=relance_pk)
    except RelanceLoyer.DoesNotExist:
        raise RelanceAssisteeRefusee("Relance introuvable.") from None
    motif = controler_et_invalider(relance.pk, aujourd_hui)
    if motif is not None:
        raise RelanceAssisteeRefusee(motif)
    with transaction.atomic():
        relance = RelanceLoyer.objects.select_for_update(of=("self",)).get(pk=relance.pk)
        if relance.statut == RelanceLoyer.STATUT_ENVOYEE:
            raise RelanceAssisteeRefusee("Cette relance est déjà envoyée.")
        reste = EcheanceLoyer.objects.get(pk=relance.echeance_id).reste_a_payer
        if reste_affiche is not None and reste_affiche != reste:
            raise RelanceAssisteeRefusee(f"Le solde a changé depuis votre lecture : il reste {euros(reste)}. Relisez avant de confirmer.")
        relance.validee_le, relance.validee_par = timezone.now(), user
        relance.save(update_fields=["validee_le", "validee_par"])
    record(Action.RELANCE_LOYER, objet_type="md_locative.relanceloyer", objet_id=relance.pk,
           details={"operation": "validee", "niveau": relance.niveau, "reste_relu": str(reste)})
    return relance
