"""Rentabilité d'exploitation des loyers (INV-02) : expliquer la variation entre deux périodes. Lecture seule, Decimal, sans valeur inventée.

Indicateur : taux d'encaissement = encaissé net ÷ attendu × 100 (deux décimales). Ce n'est PAS un rendement sur la valeur du bien : aucune valeur d'acquisition
n'est enregistrée dans l'application (dette D-L4-01). Si l'attendu d'une période est nul, le taux n'est pas calculé et le motif est affiché.

Pont en euros (somme exacte, vérifiée) : Δ encaissé = Δ loyers attendus + Δ charges attendues + Δ échéances non ventilées − Δ reste à payer des
échéances de la période + Δ décalages de dates de valeur. Le dernier terme est un RÉSIDU étiqueté : encaissements d'une période sur des échéances d'une autre.
La vacance est affichée à part, à titre indicatif (jours exacts, manque à gagner ESTIMÉ au dernier loyer connu) : elle n'entre pas dans la somme.
Sources : `EcheanceLoyer` (attendu, reste à payer), `MouvementLoyer` via `md_locative.reglements.releve` (encaissé), baux (vacance). Montants en euros, aucune conversion.
"""
import logging
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from core.pannes import traduire_panne_de_base
from core.scope import perimetre_de
from md_locative.models import EcheanceLoyer, FICHE_CONTRAT_BAIL_locat, MouvementLoyer

__all__ = ["AnalyseRefuseeError", "Facteur", "IndicateursPeriode", "Variation", "indicateurs", "comparer",
           "FORMULE_TAUX", "FORMULE_PONT", "SOURCES"]

journal = logging.getLogger(__name__)
ZERO = Decimal("0.00")
CENTIMES = Decimal("0.01")
CENT = Decimal("100")
JOURS_PAR_AN = Decimal("365")
MOIS_PAR_AN = 12
FORMULE_TAUX = "Taux d'encaissement = encaissé net de la période ÷ attendu de la période × 100"
FORMULE_PONT = ("Δ encaissé = Δ loyers attendus + Δ charges attendues + Δ non ventilé − Δ reste à payer des échéances de la période "
                "+ Δ décalages de dates de valeur (résidu)")
SOURCES = ("Échéances de loyer (attendu, reste à payer)", "Journal des règlements (encaissé net, par date de valeur)",
           "Baux (jours de vacance, manque à gagner estimé)")
MOTIF_ATTENDU_NUL = "Aucun montant attendu sur cette période : le taux d'encaissement n'est pas défini (division par zéro évitée)."


class AnalyseRefuseeError(Exception):
    """Erreur lisible : période invalide ou service momentanément indisponible."""


panne_de_base = traduire_panne_de_base(AnalyseRefuseeError, journal)


@dataclass(frozen=True)
class IndicateursPeriode:
    debut: date
    fin: date
    nb_echeances: int
    loyers_attendus: Decimal
    charges_attendues: Decimal
    non_ventile: Decimal            # échéances sans détail loyer/charges : jamais réparties au hasard
    attendu: Decimal
    reste_a_payer: Decimal          # sur les échéances de la période
    encaisse: Decimal
    decalage_dates: Decimal         # résidu : encaissé − (attendu − reste à payer)
    taux: Decimal | None
    motif_taux: str | None
    jours_vacants: int
    logements_dates_incompletes: int
    manque_a_gagner_estime: Decimal  # estimation, jamais un fait comptable


@dataclass(frozen=True)
class Facteur:
    code: str
    libelle: str
    avant: Decimal
    apres: Decimal
    effet: Decimal                  # contribution à la variation de l'encaissé (signée)
    dans_la_somme: bool = True
    estimation: bool = False
    source: str = ""


@dataclass(frozen=True)
class Variation:
    avant: IndicateursPeriode
    apres: IndicateursPeriode
    delta_encaisse: Decimal
    delta_taux: Decimal | None      # en points de pourcentage ; None si l'un des taux est indéfini
    motif_delta_taux: str | None
    facteurs: tuple
    pont_exact: bool
    formule_taux: str = FORMULE_TAUX
    formule_pont: str = FORMULE_PONT
    sources: tuple = SOURCES
    nb_baux: int = 0


def _normaliser(adresse):
    return " ".join((adresse or "").lower().split())


def _jours_couverts(intervalles, debut, fin):
    """Nombre de jours de [debut, fin] couverts par au moins un intervalle ; les chevauchements ne comptent qu'une fois."""
    fusion, total = [], 0
    for a, b in sorted((max(i, debut), min(j, fin)) for i, j in intervalles if max(i, debut) <= min(j, fin)):
        if fusion and a <= fusion[-1][1] + timedelta(days=1):
            fusion[-1][1] = max(fusion[-1][1], b)
        else:
            fusion.append([a, b])
    for a, b in fusion:
        total += (b - a).days + 1
    return total


def _vacance(baux, debut, fin):
    """(jours vacants, logements aux dates incomplètes, manque à gagner estimé). Un logement sans bail sur la période n'est pas analysé."""
    par_adresse = {}
    for bail in baux:
        adresse = _normaliser(bail.adresse_du_bien)
        if adresse and (bail.date_debut or date.min) <= fin and (bail.date_fin or date.max) >= debut:
            par_adresse.setdefault(adresse, []).append(bail)
    jours_periode = (fin - debut).days + 1
    vacants, incompletes, manque = 0, 0, ZERO
    for liste in par_adresse.values():
        if any(bail.date_debut is None for bail in liste):
            incompletes += 1       # début inconnu : la couverture n'est pas calculable, rien n'est supposé
            continue
        jours = jours_periode - _jours_couverts([(b.date_debut, b.date_fin or date.max) for b in liste], debut, fin)
        vacants += jours
        dernier = max(liste, key=lambda b: (b.date_debut, b.pk))
        manque += (Decimal(jours) * dernier.loyer_mensuel * MOIS_PAR_AN / JOURS_PAR_AN).quantize(CENTIMES, rounding=ROUND_HALF_UP)
    return vacants, incompletes, manque


def _taux(encaisse, attendu):
    if attendu <= 0:
        return None, MOTIF_ATTENDU_NUL
    return (encaisse / attendu * CENT).quantize(CENTIMES, rounding=ROUND_HALF_UP), None


def _net(mouvement):
    return mouvement.montant if mouvement.sens == MouvementLoyer.REGLEMENT else -mouvement.montant


def _verifier(debut, fin):
    if debut > fin:
        raise AnalyseRefuseeError("La période est inversée : le début suit la fin.")


@panne_de_base
def indicateurs(user, debut: date, fin: date) -> IndicateursPeriode:
    """Indicateurs de l'agence de `user` entre `debut` et `fin` (bornes comprises). Une autre agence ne voit aucun de ces montants."""
    _verifier(debut, fin)
    perimetre = perimetre_de(user)
    echeances = list(EcheanceLoyer.objects.filter(perimetre.q, date_echeance__range=(debut, fin)))
    mouvements = MouvementLoyer.objects.filter(perimetre.q, date_valeur__range=(debut, fin))
    encaisse = sum((_net(m) for m in mouvements), ZERO)
    loyers = sum((e.loyer for e in echeances if e.loyer is not None and e.charges is not None), ZERO)
    charges = sum((e.charges for e in echeances if e.loyer is not None and e.charges is not None), ZERO)
    non_ventile = sum((e.montant for e in echeances if e.loyer is None or e.charges is None), ZERO)
    attendu = sum((e.montant for e in echeances), ZERO)
    reste = sum((e.reste_a_payer for e in echeances), ZERO)
    taux, motif = _taux(encaisse, attendu)
    vacants, incompletes, manque = _vacance(list(FICHE_CONTRAT_BAIL_locat.objects.filter(perimetre.q)), debut, fin)
    return IndicateursPeriode(
        debut=debut, fin=fin, nb_echeances=len(echeances), loyers_attendus=loyers, charges_attendues=charges, non_ventile=non_ventile,
        attendu=attendu, reste_a_payer=reste, encaisse=encaisse, decalage_dates=encaisse - (attendu - reste), taux=taux, motif_taux=motif,
        jours_vacants=vacants, logements_dates_incompletes=incompletes, manque_a_gagner_estime=manque)


def _facteurs(avant, apres):
    def facteur(code, libelle, a, b, signe=1, **options):
        return Facteur(code, libelle, a, b, signe * (b - a), **options)
    return (
        facteur("loyers", "Loyers attendus", avant.loyers_attendus, apres.loyers_attendus, source=SOURCES[0]),
        facteur("charges", "Charges attendues", avant.charges_attendues, apres.charges_attendues, source=SOURCES[0]),
        facteur("non_ventile", "Échéances sans détail loyer/charges", avant.non_ventile, apres.non_ventile, source=SOURCES[0]),
        facteur("impayes", "Reste à payer des échéances (impayés)", avant.reste_a_payer, apres.reste_a_payer, signe=-1, source=SOURCES[0]),
        facteur("decalage", "Décalage de dates de valeur (résidu)", avant.decalage_dates, apres.decalage_dates, source=SOURCES[1]),
        Facteur("vacance", "Manque à gagner de vacance (estimation, indicatif, hors somme)", avant.manque_a_gagner_estime,
                apres.manque_a_gagner_estime, apres.manque_a_gagner_estime - avant.manque_a_gagner_estime, dans_la_somme=False,
                estimation=True, source=SOURCES[2]),
    )


@panne_de_base
def comparer(user, periode_avant: tuple, periode_apres: tuple) -> Variation:
    """Compare deux périodes `(début, fin)` : variation du taux et pont en euros de l'encaissé. `pont_exact` est vrai si la somme des facteurs égale Δ encaissé."""
    avant, apres = indicateurs(user, *periode_avant), indicateurs(user, *periode_apres)
    facteurs = _facteurs(avant, apres)
    delta = apres.encaisse - avant.encaisse
    somme = sum((f.effet for f in facteurs if f.dans_la_somme), ZERO)
    if avant.taux is None or apres.taux is None:
        delta_taux, motif = None, avant.motif_taux and f"Période de référence : {avant.motif_taux}" or f"Période comparée : {apres.motif_taux}"
    else:
        delta_taux, motif = apres.taux - avant.taux, None
    nb_baux = FICHE_CONTRAT_BAIL_locat.objects.filter(perimetre_de(user).q).count()
    return Variation(avant=avant, apres=apres, delta_encaisse=delta, delta_taux=delta_taux, motif_delta_taux=motif, facteurs=facteurs,
                     pont_exact=somme == delta, nb_baux=nb_baux)
