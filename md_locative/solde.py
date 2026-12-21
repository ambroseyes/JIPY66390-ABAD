"""« Pourquoi ce solde a-t-il changé ? » (INV-14) : l'explication d'un solde de loyer, CALCULÉE à partir du journal des règlements.

Aucune phrase n'est rédigée à la main : chaque ligne est un mouvement immuable du journal (`MouvementLoyer`), avec son justificatif (clé, auteur,
date d'enregistrement, règlement annulé). Le solde réglé AVANT l'existence du journal n'est jamais « reconstitué » : il apparaît comme antérieur, non
justifié. Lecture seule ; périmètre d'agence appliqué comme dans `reglements` (échéance d'une autre agence : « introuvable », aucune fuite).
"""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from core.scope import fiches_de_l_agence
from md_locative.models import EcheanceLoyer, MouvementLoyer, ReglementRefuseError
from md_locative.quittances import euros

__all__ = ["ExplicationSolde", "LigneSolde", "explication_solde"]

ZERO = Decimal("0.00")


@dataclass(frozen=True)
class LigneSolde:
    """Un mouvement du journal et son effet sur le reste à payer (`delta` négatif : le reste diminue)."""
    mouvement: MouvementLoyer
    delta: Decimal
    reste_apres: Decimal

    @property
    def libelle(self):
        return "Règlement" if self.mouvement.sens == MouvementLoyer.REGLEMENT else "Annulation"


@dataclass(frozen=True)
class ExplicationSolde:
    echeance: EcheanceLoyer
    montant_du: Decimal
    regle: Decimal
    reste_a_payer: Decimal
    statut: str
    anterieur: Decimal       # réglé avant le journal : aucun mouvement ne le justifie
    lignes: tuple
    coherent: bool           # le cumul de l'échéance est égal à l'effet net du journal (+ l'antérieur, jamais négatif)
    phrase: str


def _signe(mouvement):
    return -mouvement.montant if mouvement.sens == MouvementLoyer.REGLEMENT else mouvement.montant


def _phrase(echeance, lignes, anterieur, reste, coherent):
    if not coherent:
        return (f"Le cumul réglé de cette échéance ne correspond pas à son journal : le reste à payer affiché ({euros(reste)}) est à examiner "
                "dans le rapprochement avant toute décision.")
    if not lignes:
        if anterieur > 0:
            return (f"Aucun mouvement n'est enregistré : {euros(anterieur)} ont été réglés antérieurement au journal (non justifiés). "
                    f"Reste à payer : {euros(reste)}.")
        return f"Aucun règlement enregistré. Reste à payer : {euros(reste)}."
    derniere = lignes[-1]
    avant = derniere.reste_apres - derniere.delta
    verbe = "règlement" if derniere.mouvement.sens == MouvementLoyer.REGLEMENT else "annulation"
    return (f"Le reste à payer est passé de {euros(avant)} à {euros(derniere.reste_apres)} le {derniere.mouvement.date_valeur:%d/%m/%Y} "
            f"({verbe} de {euros(derniere.mouvement.montant)}).")


def explication_solde(user, echeance_pk, aujourd_hui: date) -> ExplicationSolde:
    """Explique le solde de l'échéance `echeance_pk` de l'agence de `user` ; `ReglementRefuseError` si elle n'existe pas dans cette agence."""
    try:
        echeance = fiches_de_l_agence(EcheanceLoyer.objects.all(), user).select_related("bail").get(pk=echeance_pk)
    except EcheanceLoyer.DoesNotExist:
        raise ReglementRefuseError("Échéance introuvable.") from None
    mouvements = list(echeance.mouvements.select_related("saisi_par", "annule").order_by("date_valeur", "pk"))
    net_regle = sum((m.montant if m.sens == MouvementLoyer.REGLEMENT else -m.montant for m in mouvements), ZERO)
    anterieur = echeance.montant_regle - net_regle
    coherent = anterieur >= 0
    anterieur = max(anterieur, ZERO) if coherent else ZERO
    reste, lignes = echeance.montant - anterieur if coherent else echeance.montant - net_regle, []
    for mouvement in mouvements:
        delta = _signe(mouvement)
        reste += delta
        lignes.append(LigneSolde(mouvement, delta, reste))
    reste_actuel = echeance.reste_a_payer
    lignes = tuple(lignes)
    return ExplicationSolde(echeance=echeance, montant_du=echeance.montant, regle=echeance.montant_regle, reste_a_payer=reste_actuel,
                            statut=echeance.statut(aujourd_hui), anterieur=anterieur, lignes=lignes, coherent=coherent,
                            phrase=_phrase(echeance, lignes, anterieur, reste_actuel, coherent))
