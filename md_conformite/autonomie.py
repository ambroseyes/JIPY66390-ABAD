"""Scénario « échéance contractuelle » du moteur d'autonomie, sur les échéances de conformité existantes (AUTO-1).

1. Une commande planifiée (`detecter_echeances_conformite`) lit les échéances ouvertes et publie `echeance_conformite.approche.v1`
   (ADR-0007 : les événements temporels ne sont jamais émis par un écran).
2. Un déclencheur propose une tâche « suivre l'échéance », à faire par une PERSONNE : c'est une suggestion (niveau assisté), le système ne peut
   rien accomplir à sa place.
3. La clôture est VÉRIFIÉE sur la fiche réelle : la tâche ne s'acquitte que si l'échéance est marquée « faite » dans l'agence.

« Fait » dit qu'une échéance SAISIE est faite, jamais que l'obligation est remplie (voir `EcheanceConformite`). L'action est classée à risque
juridique : elle ne pourrait jamais être automatique, même avec un exécuteur.
"""
import logging
from datetime import timedelta

from django.db import DatabaseError, transaction

from core.autonomie import ActionDef, Niveau, Risque, enregistrer_action
from core.declencheurs import declencher
from core.evenements import publier
from core.machine import TransitionRefusee
from core.models import EvenementMetier, Tache
from core.services import organisation_de
from core.taches import acquitter
from md_conformite.models import EcheanceConformite

logger = logging.getLogger(__name__)
ACTION_SUIVRE = "conformite.suivre_echeance"
EVENEMENT_APPROCHE = "echeance_conformite.approche.v1"
# Hypothèse métier à confirmer : on prévient 30 jours avant l'échéance.
DELAI_PREAVIS_JOURS = 30
SEUIL_URGENT_JOURS = 7
MOTIF_INTROUVABLE = "L'échéance n'existe plus dans l'agence."
MOTIF_NON_FAITE = "L'échéance n'est pas marquée comme faite."


def _echeance_de(tache):
    try:
        identifiant = int(tache.objet_id)
    except ValueError:
        return None
    return EcheanceConformite.objects.filter(pk=identifiant, user__membre__organisation=tache.organisation).first()


def verifier_cloture(tache):
    """Motif de refus, ou None si l'échéance de l'agence est bien marquée faite."""
    echeance = _echeance_de(tache)
    if echeance is None:
        return MOTIF_INTROUVABLE
    return None if echeance.statut == EcheanceConformite.FAIT else MOTIF_NON_FAITE


def _titre(evenement):
    echeance = EcheanceConformite.objects.get(pk=evenement.objet_id)
    return f"{echeance.intitule} — échéance du {echeance.date_echeance:%d/%m/%Y}"


def _priorite(evenement):
    jours = evenement.charge["jours"]
    return 1 if jours <= 0 else 2 if jours <= SEUIL_URGENT_JOURS else 3


def enregistrer():
    """Déclare l'action et son déclencheur ; appelée une fois au démarrage de l'application."""
    enregistrer_action(ActionDef(code=ACTION_SUIVRE, libelle="Suivre une échéance de conformité", risque=Risque(juridique=True),
                                 niveau_defaut=Niveau.ASSISTE, handler=None, verifier=verifier_cloture))
    declencher("conformite_a_suivre", evenement=EVENEMENT_APPROCHE, action=ACTION_SUIVRE, titre=_titre, priorite=_priorite)


def detecter_echeances(aujourd_hui, horizon_jours=DELAI_PREAVIS_JOURS):
    """Annonce chaque échéance ouverte qui tombe dans l'horizon (ou est dépassée), une seule fois par date d'échéance. Renvoie le nombre annoncé."""
    annoncees = 0
    ouvertes = EcheanceConformite.objects.filter(statut=EcheanceConformite.A_FAIRE, date_echeance__lte=aujourd_hui + timedelta(days=horizon_jours))
    for echeance in ouvertes.select_related("user"):
        organisation = organisation_de(echeance.user)
        if organisation is None:
            continue
        cle = f"{echeance.pk}:{echeance.date_echeance.isoformat()}"
        with transaction.atomic():
            deja = EvenementMetier.objects.filter(type=EVENEMENT_APPROCHE, objet_type=echeance._meta.label_lower,
                                                  objet_id=str(echeance.pk), charge__cle=cle).exists()
            if deja:
                continue
            publier(EVENEMENT_APPROCHE, organisation=organisation, objet=echeance,
                    charge={"cle": cle, "jours": (echeance.date_echeance - aujourd_hui).days})
            annoncees += 1
    return annoncees


def cloturer_taches_de(user, echeance):
    """AUTO-7 : après « faite », clôt les tâches ouvertes de suivi de cette échéance, par `acquitter` (la clôture est vérifiée sur la fiche réelle).

    Secondaire : un refus du moteur ou une panne ne doivent JAMAIS empêcher de marquer l'échéance faite ; on journalise et la tâche reste ouverte.
    Renvoie le nombre de tâches closes.
    """
    organisation = organisation_de(user)
    if organisation is None:
        return 0
    closes = 0
    try:
        ouvertes = Tache.objects.filter(organisation=organisation, code_action=ACTION_SUIVRE, objet_type=echeance._meta.label_lower,
                                        objet_id=str(echeance.pk), statut__in=("proposee", "escaladee"))
        for tache in ouvertes:
            try:
                acquitter(user, tache)
                closes += 1
            except TransitionRefusee:
                logger.warning("tâche %s : clôture automatique refusée", tache.pk)
    except DatabaseError:
        logger.exception("clôture automatique des tâches de l'échéance %s impossible", echeance.pk)
    return closes
