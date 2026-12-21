"""Règlements de loyer : enregistrer, annuler, rapprocher, relever. Toute écriture passe par ici, dans une transaction, sous verrou de ligne.

Garanties : montants `Decimal` exacts (flottant, texte, plus de deux décimales : refusés, jamais arrondis en silence) ; jamais de trop-perçu ;
une clé d'idempotence ne crée qu'un mouvement ; le cumul de l'échéance varie dans la même transaction que le journal.
Le solde réglé AVANT le journal n'est jamais « reconstitué » : le rapprochement le signale comme antérieur.
"""
import logging
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation

from django.db import transaction

from core.pannes import traduire_panne_de_base
from core.scope import fiches_de_l_agence
from md_locative.models import EcheanceLoyer, FICHE_CONTRAT_BAIL_locat, MouvementLoyer, ReglementRefuseError

__all__ = ["ReglementRefuseError", "ReleveInvalide", "BailIntrouvable", "Resultat", "Ecart", "Releve", "enregistrer_reglement", "annuler_reglement", "annuler_cumul", "rapprocher", "releve"]

journal = logging.getLogger(__name__)
panne_de_base = traduire_panne_de_base(ReglementRefuseError, journal)

class ReleveInvalide(ReglementRefuseError):
    """Entrée invalide du relevé (période inversée, nature inconnue) : la demande est à corriger, ce n'est pas une panne."""


class BailIntrouvable(ReleveInvalide):
    """Bail inconnu ou d'une autre agence : indiscernables, pour ne rien révéler."""


CENTIMES = Decimal("0.01")
LONGUEUR_CLE_MAX = 100
LONGUEUR_MOTIF_MAX = 200
NATURE_ANTERIEUR, NATURE_ECART = "anterieur", "ecart"


@dataclass(frozen=True)
class Resultat:
    mouvement: MouvementLoyer
    rejoue: bool


@dataclass(frozen=True)
class Ecart:
    echeance: EcheanceLoyer
    cumul: Decimal
    journal: Decimal
    nature: str


@dataclass(frozen=True)
class Releve:
    encaisse: Decimal
    annule: Decimal
    net: Decimal
    lignes: tuple


def _montant_valide(montant):
    if not isinstance(montant, Decimal) or not montant.is_finite():
        raise ReglementRefuseError("Le montant doit être un nombre décimal.")
    try:
        arrondi = montant.quantize(CENTIMES)
    except InvalidOperation:
        raise ReglementRefuseError("Le montant est trop grand.") from None
    if arrondi != montant:
        raise ReglementRefuseError("Le montant ne peut pas avoir plus de deux décimales.")
    if montant <= 0:
        raise ReglementRefuseError("Le montant doit être strictement positif.")
    return arrondi


def _cle_valide(cle):
    cle = (cle or "").strip() if isinstance(cle, str) or cle is None else ""
    if not cle or len(cle) > LONGUEUR_CLE_MAX:
        raise ReglementRefuseError(f"Une clé d'idempotence de 1 à {LONGUEUR_CLE_MAX} caractères est obligatoire.")
    return cle


def _echeance_verrouillee(echeance_pk, auteur):
    """L'échéance, verrouillée, si elle appartient à l'agence de `auteur` ; sinon « introuvable » (aucune fuite sur l'existence d'une autre agence)."""
    try:
        return fiches_de_l_agence(EcheanceLoyer.objects.select_for_update(), auteur).get(pk=echeance_pk)
    except EcheanceLoyer.DoesNotExist:
        raise ReglementRefuseError("Échéance introuvable.") from None


def _reglements_actifs(echeance):
    return MouvementLoyer.objects.filter(echeance=echeance, sens=MouvementLoyer.REGLEMENT, annulation__isnull=True)


def _date_du_dernier_reglement(echeance):
    """Date de valeur la plus récente parmi les règlements non annulés ; sans eux, le cumul antérieur garde sa date, un cumul nul n'en a pas."""
    dates = list(_reglements_actifs(echeance).values_list("date_valeur", flat=True))
    if dates:
        return max(dates)
    return echeance.date_dernier_reglement if echeance.montant_regle > 0 else None


def enregistrer_reglement(echeance_pk, montant, date_valeur, cle_idempotence, auteur, aujourd_hui: date) -> Resultat:
    """Enregistre un règlement ; rejoué avec la même clé et le même montant, renvoie le mouvement existant (`rejoue=True`)."""
    montant = _montant_valide(montant)
    cle = _cle_valide(cle_idempotence)
    if date_valeur > aujourd_hui:
        raise ReglementRefuseError("Un règlement ne peut pas être daté dans le futur.")
    with transaction.atomic():
        echeance = _echeance_verrouillee(echeance_pk, auteur)
        existant = MouvementLoyer.objects.filter(echeance=echeance, cle_idempotence=cle).first()
        if existant is not None:
            if existant.sens == MouvementLoyer.REGLEMENT and existant.montant == montant:
                return Resultat(existant, rejoue=True)
            raise ReglementRefuseError("Cette clé d'idempotence a déjà servi pour un autre mouvement.")
        if montant > echeance.reste_a_payer:
            raise ReglementRefuseError(f"Ce montant dépasse le reste à payer ({echeance.reste_a_payer} €).")
        mouvement = MouvementLoyer.objects.create(
            user=echeance.user, echeance=echeance, sens=MouvementLoyer.REGLEMENT, montant=montant, date_valeur=date_valeur,
            cle_idempotence=cle, saisi_par=auteur)
        echeance.montant_regle += montant
        echeance.date_dernier_reglement = max(filter(None, [echeance.date_dernier_reglement, date_valeur]))
        echeance.save(update_fields=["montant_regle", "date_dernier_reglement"])
    return Resultat(mouvement, rejoue=False)


def _motif_valide(motif):
    motif = (motif or "").strip()
    if not motif or len(motif) > LONGUEUR_MOTIF_MAX:
        raise ReglementRefuseError(f"Un motif de 1 à {LONGUEUR_MOTIF_MAX} caractères est obligatoire.")
    return motif


def _annulation(echeance, montant, date_valeur, motif, auteur, annule=None):
    return MouvementLoyer.objects.create(user=echeance.user, echeance=echeance, sens=MouvementLoyer.ANNULATION, montant=montant,
                                         date_valeur=date_valeur, annule=annule, motif=motif, saisi_par=auteur)


def annuler_reglement(mouvement_pk, motif, auteur) -> MouvementLoyer:
    """Annule UN règlement par un mouvement inverse, daté du règlement annulé (la période reste cohérente) ; une seule fois."""
    motif = _motif_valide(motif)
    with transaction.atomic():
        try:
            echeance_id = (MouvementLoyer.objects.filter(echeance__in=fiches_de_l_agence(EcheanceLoyer.objects.all(), auteur))
                           .values_list("echeance_id", flat=True).get(pk=mouvement_pk))
        except MouvementLoyer.DoesNotExist:
            raise ReglementRefuseError("Mouvement introuvable.") from None
        echeance = _echeance_verrouillee(echeance_id, auteur)
        mouvement = MouvementLoyer.objects.get(pk=mouvement_pk)
        if mouvement.sens == MouvementLoyer.ANNULATION:
            raise ReglementRefuseError("Une annulation ne s'annule pas : saisissez un nouveau règlement.")
        if MouvementLoyer.objects.filter(annule=mouvement).exists():
            raise ReglementRefuseError("Ce règlement est déjà annulé.")
        annulation = _annulation(echeance, mouvement.montant, mouvement.date_valeur, motif, auteur, annule=mouvement)
        echeance.montant_regle -= mouvement.montant
        echeance.date_dernier_reglement = _date_du_dernier_reglement(echeance)
        echeance.save(update_fields=["montant_regle", "date_dernier_reglement"])
    return annulation


def annuler_cumul(echeance_pk, auteur) -> list:
    """Annule tout le réglé d'une échéance : chaque règlement actif, puis le solde antérieur au journal. Refuse si le journal dépasse le cumul."""
    with transaction.atomic():
        echeance = _echeance_verrouillee(echeance_pk, auteur)
        actifs = list(_reglements_actifs(echeance))
        anterieur = echeance.montant_regle - sum((m.montant for m in actifs), Decimal("0"))
        if anterieur < 0:
            raise ReglementRefuseError("Le journal dépasse le cumul de l'échéance : un rapprochement est nécessaire avant toute annulation.")
        if not actifs and anterieur == 0:
            raise ReglementRefuseError("Aucun règlement à annuler pour cette échéance.")
        lignes = [_annulation(echeance, m.montant, m.date_valeur, "annulation du cumul", auteur, annule=m) for m in actifs]
        if anterieur > 0:
            lignes.append(_annulation(echeance, anterieur, echeance.date_dernier_reglement or echeance.date_echeance,
                                      "solde antérieur au journal", auteur))
        echeance.montant_regle, echeance.date_dernier_reglement = Decimal("0.00"), None
        echeance.save(update_fields=["montant_regle", "date_dernier_reglement"])
    return lignes


def _net(sens, montant):
    return montant if sens == MouvementLoyer.REGLEMENT else -montant


@panne_de_base
def rapprocher(user) -> tuple:
    """Compare, pour chaque échéance de l'agence de `user`, le cumul au net du journal. Lecture seule ; ne corrige jamais rien.

    `anterieur` : aucune ligne de journal, un cumul non nul (réglé avant le journal : non justifiable, non inventé).
    `ecart` : des lignes existent et leur net diffère du cumul (à examiner par une personne).
    """
    net_par_echeance, avec_lignes = {}, set()
    for echeance_id, sens, montant, annule_id in (MouvementLoyer.objects.filter(echeance__in=fiches_de_l_agence(EcheanceLoyer.objects.all(), user))
                                                  .values_list("echeance_id", "sens", "montant", "annule_id")):
        avec_lignes.add(echeance_id)
        if sens == MouvementLoyer.ANNULATION and annule_id is None:
            continue   # efface le solde antérieur au journal : ce solde n'y figurait pas, l'effacement n'y change rien
        net_par_echeance[echeance_id] = net_par_echeance.get(echeance_id, Decimal("0")) + _net(sens, montant)
    ecarts = []
    for echeance in fiches_de_l_agence(EcheanceLoyer.objects.all(), user).select_related("bail").order_by("bail_id", "numero"):
        journal = net_par_echeance.get(echeance.pk, Decimal("0"))
        if echeance.montant_regle == journal:
            continue
        nature = NATURE_ECART if echeance.pk in avec_lignes else NATURE_ANTERIEUR
        ecarts.append(Ecart(echeance, echeance.montant_regle, journal, nature))
    return tuple(ecarts)


@panne_de_base
def releve(user, debut: date, fin: date, *, bail_pk=None, sens=None) -> Releve:
    """Encaissé, annulé et net entre deux dates de valeur (bornes comprises) ; `lignes` est exactement ce qui compose ces trois chiffres.

    Filtres facultatifs, appliqués avant tout total : `bail_pk` (un bail de l'agence, sinon « introuvable ») et `sens` (règlement ou annulation).
    """
    if debut > fin:
        raise ReleveInvalide("La période est inversée : le début suit la fin.")
    if sens not in (None, MouvementLoyer.REGLEMENT, MouvementLoyer.ANNULATION):
        raise ReleveInvalide("Nature de mouvement inconnue.")
    echeances = fiches_de_l_agence(EcheanceLoyer.objects.all(), user)
    if bail_pk is not None:
        echeances = echeances.filter(bail_id=bail_pk)
        if not echeances.exists() and not fiches_de_l_agence(FICHE_CONTRAT_BAIL_locat.objects.filter(pk=bail_pk), user).exists():
            raise BailIntrouvable("Bail introuvable.")
    mouvements = MouvementLoyer.objects.filter(echeance__in=echeances, date_valeur__range=(debut, fin))
    if sens is not None:
        mouvements = mouvements.filter(sens=sens)
    lignes = tuple(mouvements.select_related("echeance__bail").order_by("date_valeur", "pk"))
    encaisse = sum((m.montant for m in lignes if m.sens == MouvementLoyer.REGLEMENT), Decimal("0.00"))
    annule = sum((m.montant for m in lignes if m.sens == MouvementLoyer.ANNULATION), Decimal("0.00"))
    return Releve(encaisse=encaisse, annule=annule, net=encaisse - annule, lignes=lignes)
