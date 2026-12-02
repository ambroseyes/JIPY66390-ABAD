"""Grand livre en partie double : ouvrir une période, passer une écriture équilibrée, extourner, clôturer, balancer.

Toute écriture : transaction atomique, droits vérifiés côté serveur (refus par défaut), références limitées à l'agence de l'auteur, période
ouverte obligatoire, équilibre exact en `Decimal`. Une correction est une extourne liée. Rien n'est jamais modifié ni supprimé.
Aucune conformité réglementaire n'est affirmée : le plan comptable et les règles de clôture applicables restent à valider.
"""
import logging
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from core.autorisation import peut
from core.catalogue import COMPTA_CLOTURER, DONNEES_ECRIRE
from core.pannes import traduire_panne_de_base
from core.scope import utilisateurs_du_perimetre, verrouiller_agence
from md_cptable.models import (EcritureComptable, EcritureRefuseeError, FICHE_COMPTE_COMPTABLE, FICHE_JOURNAL_COMPTABLE, LigneEcriture,
                               PeriodeComptable)

__all__ = ["EcritureRefuseeError", "LigneBalance", "Balance", "ouvrir_periode", "passer_ecriture", "extourner", "cloturer_periode",
           "balance", "detail_du_compte"]

journal = logging.getLogger(__name__)
panne_de_base = traduire_panne_de_base(EcritureRefuseeError, journal)

CENTIMES = Decimal("0.01")
ZERO = Decimal("0.00")
LONGUEUR_CLE_MAX, LONGUEUR_LIBELLE_MAX, LONGUEUR_MOTIF_MAX = 100, 200, 200


@dataclass(frozen=True)
class LigneBalance:
    compte: FICHE_COMPTE_COMPTABLE
    debit: Decimal
    credit: Decimal
    solde: Decimal


@dataclass(frozen=True)
class Balance:
    lignes: tuple
    total_debit: Decimal
    total_credit: Decimal

    @property
    def equilibree(self):
        return self.total_debit == self.total_credit


def _exiger(auteur, permission):
    if not peut(auteur, permission):
        raise EcritureRefuseeError("Vous n'avez pas le droit d'effectuer cette opération comptable.")


def _montant(valeur, nom):
    """Montant lu strictement : un `Decimal` fini, positif ou nul, à deux décimales au plus ; jamais de flottant ni d'arrondi silencieux."""
    if not isinstance(valeur, Decimal) or not valeur.is_finite():
        raise EcritureRefuseeError(f"Le {nom} doit être un nombre décimal.")
    try:
        arrondi = valeur.quantize(CENTIMES)
    except InvalidOperation:
        raise EcritureRefuseeError(f"Le {nom} est trop grand.") from None
    if arrondi != valeur or valeur < 0:
        raise EcritureRefuseeError(f"Le {nom} doit être positif, avec deux décimales au plus.")
    return arrondi


def _texte(valeur, nom, maximum):
    valeur = (valeur or "").strip() if isinstance(valeur, str) or valeur is None else ""
    if not valeur or len(valeur) > maximum:
        raise EcritureRefuseeError(f"Un {nom} de 1 à {maximum} caractères est obligatoire.")
    return valeur


def _lignes_valides(lignes):
    """Liste de (compte, débit, crédit) -> liste contrôlée ; au moins deux lignes, un seul côté strictement positif par ligne, équilibre exact."""
    lignes = list(lignes)
    if len(lignes) < 2:
        raise EcritureRefuseeError("Une écriture comporte au moins deux lignes.")
    controlees = []
    for compte, debit, credit in lignes:
        debit, credit = _montant(debit, "débit"), _montant(credit, "crédit")
        if (debit > 0) == (credit > 0):
            raise EcritureRefuseeError("Chaque ligne porte un montant strictement positif au débit OU au crédit, jamais les deux ni aucun.")
        controlees.append((compte, debit, credit))
    if sum((d for _, d, _ in controlees), ZERO) != sum((c for _, _, c in controlees), ZERO):
        raise EcritureRefuseeError("L'écriture n'est pas équilibrée : le total des débits diffère du total des crédits.")
    return controlees


@panne_de_base
def ouvrir_periode(auteur, debut: date, fin: date) -> PeriodeComptable:
    _exiger(auteur, DONNEES_ECRIRE)
    if debut > fin:
        raise EcritureRefuseeError("La période est inversée : le début suit la fin.")
    with transaction.atomic():
        verrouiller_agence(auteur)       # D-FIN-9 : deux ouvertures simultanées ne se croisent plus
        existantes = PeriodeComptable.objects.filter(user__in=utilisateurs_du_perimetre(auteur), debut__lte=fin, fin__gte=debut)
        if existantes.exists():
            raise EcritureRefuseeError("Cette période chevauche une période existante de l'agence.")
        return PeriodeComptable.objects.create(user=auteur, debut=debut, fin=fin)


def _periode_ouverte(auteur, date_ecriture):
    periode = PeriodeComptable.objects.select_for_update().filter(
        user__in=utilisateurs_du_perimetre(auteur), debut__lte=date_ecriture, fin__gte=date_ecriture).first()
    if periode is None:
        raise EcritureRefuseeError("Aucune période comptable ne couvre cette date : ouvrez d'abord la période.")
    if periode.statut == PeriodeComptable.CLOTUREE:
        raise EcritureRefuseeError("La période de cette date est clôturée : aucune écriture n'y est possible.")
    return periode


def _enregistrer(auteur, journal, periode, date_ecriture, libelle, ref_piece, cle, lignes, extourne_de=None, motif=""):
    numero = (EcritureComptable.objects.filter(journal=journal).aggregate(dernier=Max("numero"))["dernier"] or 0) + 1
    ecriture = EcritureComptable.objects.create(
        user=auteur, journal=journal, periode=periode, numero=numero, date_ecriture=date_ecriture, libelle=libelle,
        ref_piece=ref_piece, cle_idempotence=cle, extourne_de=extourne_de, motif=motif, saisi_par=auteur)
    LigneEcriture.objects.bulk_create([LigneEcriture(ecriture=ecriture, compte=c, debit=d, credit=cr) for c, d, cr in lignes])
    return ecriture


@panne_de_base
def passer_ecriture(auteur, journal, date_ecriture: date, libelle, lignes, ref_piece="", cle_idempotence="") -> EcritureComptable:
    """Passe une écriture équilibrée ; rejouée avec la même clé et le même contenu, renvoie l'écriture existante."""
    _exiger(auteur, DONNEES_ECRIRE)
    libelle = _texte(libelle, "libellé", LONGUEUR_LIBELLE_MAX)
    cle = (cle_idempotence or "").strip()
    if len(cle) > LONGUEUR_CLE_MAX:
        raise EcritureRefuseeError("Cette clé d'idempotence est trop longue.")
    lignes = _lignes_valides(lignes)
    perimetre = utilisateurs_du_perimetre(auteur)
    if not FICHE_JOURNAL_COMPTABLE.objects.filter(pk=getattr(journal, "pk", None), user__in=perimetre).exists():
        raise EcritureRefuseeError("Ce journal n'appartient pas à votre agence.")
    comptes = {compte.pk for compte, _, _ in lignes}
    if FICHE_COMPTE_COMPTABLE.objects.filter(pk__in=comptes, user__in=perimetre).count() != len(comptes):
        raise EcritureRefuseeError("Un compte de l'écriture n'appartient pas à votre agence.")
    with transaction.atomic():
        FICHE_JOURNAL_COMPTABLE.objects.select_for_update().get(pk=journal.pk)    # sérialise la numérotation du journal
        if cle:
            existante = EcritureComptable.objects.filter(user__in=perimetre, cle_idempotence=cle).first()
            if existante is not None:
                demandees = sorted((compte.pk, debit, credit) for compte, debit, credit in lignes)
                enregistrees = sorted(existante.lignes.values_list("compte_id", "debit", "credit"))
                if existante.date_ecriture == date_ecriture and existante.journal_id == journal.pk and existante.libelle == libelle \
                        and demandees == enregistrees:
                    return existante
                raise EcritureRefuseeError("Cette clé d'idempotence a déjà servi pour une autre écriture.")
        periode = _periode_ouverte(auteur, date_ecriture)
        return _enregistrer(auteur, journal, periode, date_ecriture, libelle, (ref_piece or "").strip()[:200], cle, lignes)


@panne_de_base
def extourner(auteur, ecriture_pk, date_ecriture: date, motif) -> EcritureComptable:
    """Corrige une écriture par son inverse (débits et crédits échangés), liée à l'originale ; une seule fois, jamais une extourne."""
    _exiger(auteur, DONNEES_ECRIRE)
    motif = _texte(motif, "motif", LONGUEUR_MOTIF_MAX)
    with transaction.atomic():
        visible = EcritureComptable.objects.filter(pk=ecriture_pk, user__in=utilisateurs_du_perimetre(auteur)).values_list("journal_id", flat=True).first()
        if visible is None:
            raise EcritureRefuseeError("Écriture introuvable.")
        FICHE_JOURNAL_COMPTABLE.objects.select_for_update().get(pk=visible)       # même verrou que passer_ecriture : numérotation sérialisée
        originale = EcritureComptable.objects.select_for_update().get(pk=ecriture_pk)
        if originale.extourne_de_id is not None:
            raise EcritureRefuseeError("Une extourne ne s'extourne pas : passez une nouvelle écriture.")
        if EcritureComptable.objects.filter(extourne_de=originale).exists():
            raise EcritureRefuseeError("Cette écriture est déjà extournée.")
        periode = _periode_ouverte(auteur, date_ecriture)
        inverses = [(l.compte, l.credit, l.debit) for l in originale.lignes.select_related("compte")]
        return _enregistrer(auteur, originale.journal, periode, date_ecriture, f"Extourne : {originale.libelle}"[:200], originale.ref_piece,
                            "", inverses, extourne_de=originale, motif=motif)


@panne_de_base
def cloturer_periode(auteur, periode_pk) -> PeriodeComptable:
    """Clôture une période (gérant) après avoir vérifié que ses écritures s'équilibrent ; irréversible dans cette version."""
    _exiger(auteur, COMPTA_CLOTURER)
    with transaction.atomic():
        periode = PeriodeComptable.objects.select_for_update().filter(pk=periode_pk, user__in=utilisateurs_du_perimetre(auteur)).first()
        if periode is None:
            raise EcritureRefuseeError("Période introuvable.")
        if periode.statut == PeriodeComptable.CLOTUREE:
            raise EcritureRefuseeError("Cette période est déjà clôturée.")
        lignes = LigneEcriture.objects.filter(ecriture__periode=periode).values_list("debit", "credit")
        if sum((d for d, _ in lignes), ZERO) != sum((c for _, c in lignes), ZERO):
            raise EcritureRefuseeError("Clôture refusée : les écritures de la période ne s'équilibrent pas.")
        periode.statut, periode.cloturee_le, periode.cloturee_par = PeriodeComptable.CLOTUREE, timezone.now(), auteur
        periode.save(update_fields=["statut", "cloturee_le", "cloturee_par"])
        return periode


@panne_de_base
def balance(utilisateurs, debut: date, fin: date) -> Balance:
    """Balance par compte entre deux dates d'écriture (bornes comprises) ; lecture seule. `detail_du_compte` donne les lignes de chaque chiffre."""
    if debut > fin:
        raise EcritureRefuseeError("La période est inversée : le début suit la fin.")
    cumuls = {}
    lignes = (LigneEcriture.objects.filter(ecriture__user__in=utilisateurs, ecriture__date_ecriture__range=(debut, fin))
              .select_related("compte"))
    for ligne in lignes:
        debit, credit = cumuls.get(ligne.compte, (ZERO, ZERO))
        cumuls[ligne.compte] = (debit + ligne.debit, credit + ligne.credit)
    resultat = tuple(LigneBalance(compte, debit, credit, debit - credit)
                     for compte, (debit, credit) in sorted(cumuls.items(), key=lambda element: (element[0].code, element[0].pk)))
    return Balance(resultat, sum((l.debit for l in resultat), ZERO), sum((l.credit for l in resultat), ZERO))


@panne_de_base
def detail_du_compte(utilisateurs, compte, debut: date, fin: date) -> tuple:
    """Les lignes d'écriture qui composent le débit et le crédit d'un compte sur la période : l'explication d'un chiffre de la balance."""
    return tuple(LigneEcriture.objects.filter(ecriture__user__in=utilisateurs, compte=compte, ecriture__date_ecriture__range=(debut, fin))
                 .select_related("ecriture").order_by("ecriture__date_ecriture", "pk"))
