"""Phase 7, P7.1 : propose AUTOMATIQUEMENT des relances de loyer en brouillon. Rien n'est jamais envoyé.

Pour chaque loyer en retard et chaque niveau que les règles de la P6.5 autorisent, un brouillon est créé, marqué « proposée
automatiquement » et NON validé : une personne doit le relire et le valider (qui, quand) avant de pouvoir le marquer envoyé ou
l'envoyer. Ce module n'importe aucune fonction d'envoi. Tout-ou-rien par exécution (transaction), plafond par exécution, relançable
sans doublon. Les textes restent des brouillons NON validés juridiquement. Aucune IA n'intervient : ce sont les règles de la P6.5.
"""
import logging
from dataclasses import dataclass

from django.db import IntegrityError, transaction
from django.db.models import F

from audit.models import Action
from audit.services import record
from md_locative.models import EcheanceLoyer, RelanceLoyer
from md_locative.relances import NIVEAUX, RelanceImpossibleError, rediger_relance, verifier

logger = logging.getLogger(__name__)

PLAFOND_PAR_EXECUTION = 500   # brouillons créés au plus par exécution : une panne ou une boucle ne peut pas inonder les agences
MODE_AUTOMATIQUE = "automatique"


@dataclass(frozen=True)
class ResultatProposition:
    """Ce qu'une exécution a créé (ou créerait à blanc), ce qui existait déjà, et si le plafond a arrêté le lot."""

    creees: tuple               # couples (identifiant du loyer, niveau) créés (ou qui seraient créés à blanc)
    deja_presentes: tuple       # couples déjà présents (doublon évité, y compris par la base)
    plafond_atteint: bool


def _loyers_en_retard(aujourd_hui):
    """Les loyers échus et non soldés, du plus ancien au plus récent, avec ce qu'il faut pour rédiger sans requête de plus."""
    return (EcheanceLoyer.objects.filter(date_echeance__lt=aujourd_hui, montant_regle__lt=F("montant"))
            .select_related("bail__locataire", "bail__proprietaire").prefetch_related("relances").order_by("date_echeance", "pk"))


def proposer_relances(aujourd_hui, *, a_blanc=False, plafond=None):
    """Crée en brouillon les relances que les règles autorisent ; renvoie ce qui a été (ou serait) créé. `a_blanc` n'écrit rien."""
    plafond = PLAFOND_PAR_EXECUTION if plafond is None else plafond
    creees, presentes, atteint = [], [], False
    with transaction.atomic():
        for echeance in _loyers_en_retard(aujourd_hui):
            par_niveau = {r.niveau: r for r in echeance.relances.all()}
            for niveau in NIVEAUX:
                try:
                    verifier(echeance, niveau, aujourd_hui, par_niveau)
                except RelanceImpossibleError:
                    continue
                if len(creees) >= plafond:
                    atteint = True
                    break
                if a_blanc:
                    creees.append((echeance.pk, niveau))
                    continue
                objet, corps = rediger_relance(echeance, niveau, aujourd_hui)
                try:
                    with transaction.atomic():    # point de sauvegarde : un doublon concurrent n'abîme pas le reste de l'exécution
                        relance = RelanceLoyer.objects.create(user=echeance.user, echeance=echeance, niveau=niveau, objet=objet,
                                                              corps=corps, proposee_automatiquement=True,
                                                              reste_a_la_redaction=echeance.reste_a_payer)
                except IntegrityError:
                    presentes.append((echeance.pk, niveau))
                    continue
                creees.append((echeance.pk, niveau))
                record(Action.RELANCE_LOYER, objet_type="md_locative.relanceloyer", objet_id=relance.pk,
                       details={"operation": "proposee", "niveau": niveau, "mode": MODE_AUTOMATIQUE})
            if atteint:
                break
    return ResultatProposition(creees=tuple(creees), deja_presentes=tuple(presentes), plafond_atteint=atteint)
