"""Simulation indicative d'un prêt à taux fixe et mensualités constantes (calcul pur : aucune lecture ni écriture en base).

Hypothèses, affichées avec le résultat : taux mensuel = taux annuel / 12 ; mensualité constante M = P·r / (1 − (1 + r)^−n) (P/n si le taux est nul),
arrondie au centime ; intérêts du mois = capital restant dû × r, arrondis au centime ; la dernière mensualité solde le capital restant et absorbe
les écarts d'arrondi, de sorte que le capital remboursé vaut exactement le montant emprunté. Hors assurance, frais de dossier, garantie : ce n'est ni
un TAEG ni une offre de prêt.
"""
import calendar
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, localcontext

DUREE_MAXIMALE = 600                 # mois (50 ans) : borne le tableau d'amortissement et le calcul
ANNEE_MAXIMALE = 2200                # la dernière échéance doit rester une date valide
CENTIME = Decimal("0.01")
TAUX_MAXIMUM = Decimal("100")
MOIS_PAR_AN = 12


@dataclass(frozen=True)
class LigneAmortissement:
    numero: int
    date: date
    mensualite: Decimal
    interets: Decimal
    capital: Decimal
    restant: Decimal


@dataclass(frozen=True)
class Simulation:
    montant: Decimal
    taux: Decimal
    nb_mois: int
    mensualite: Decimal              # mensualité constante (la dernière peut différer de quelques centimes)
    total_interets: Decimal
    cout_total: Decimal
    lignes: tuple[LigneAmortissement, ...]


def _ajouter_mois(depart: date, mois: int) -> date:
    """Date `mois` mois après `depart`, le jour du mois étant ramené à la fin du mois si besoin (31 janvier + 1 mois = 28 ou 29 février)."""
    index = depart.month - 1 + mois
    annee, numero_du_mois = depart.year + index // MOIS_PAR_AN, index % MOIS_PAR_AN + 1
    return date(annee, numero_du_mois, min(depart.day, calendar.monthrange(annee, numero_du_mois)[1]))


def _arrondi(valeur: Decimal) -> Decimal:
    return valeur.quantize(CENTIME, rounding=ROUND_HALF_UP)


def _verifier(montant: Decimal, taux: Decimal, nb_mois: int, premiere_echeance: date) -> None:
    """Refuse toute entrée hors bornes ; le message ne reprend jamais la valeur saisie."""
    if montant <= 0:
        raise ValueError("Le montant doit être strictement positif.")
    if taux < 0 or taux > TAUX_MAXIMUM:
        raise ValueError("Le taux doit être compris entre 0 et 100 %.")
    if not 1 <= nb_mois <= DUREE_MAXIMALE:
        raise ValueError(f"La durée doit être comprise entre 1 et {DUREE_MAXIMALE} mois.")
    if premiere_echeance.year + (premiere_echeance.month - 1 + nb_mois) // MOIS_PAR_AN > ANNEE_MAXIMALE:
        raise ValueError("La date de première échéance est trop lointaine.")


def simuler_pret(montant: Decimal, taux: Decimal, nb_mois: int, premiere_echeance: date) -> Simulation:
    """Tableau d'amortissement d'un prêt de `montant` € au taux annuel `taux` % sur `nb_mois` mensualités, la première le `premiere_echeance`."""
    _verifier(montant, taux, nb_mois, premiere_echeance)
    with localcontext() as contexte:
        contexte.prec = 60
        taux_mensuel = taux / 100 / MOIS_PAR_AN
        if taux_mensuel == 0:
            mensualite = _arrondi(montant / nb_mois)
        else:
            mensualite = _arrondi(montant * taux_mensuel / (1 - (1 + taux_mensuel) ** -nb_mois))
        restant, lignes = montant, []
        for numero in range(1, nb_mois + 1):
            interets = _arrondi(restant * taux_mensuel)
            capital = restant if numero == nb_mois else min(mensualite - interets, restant)
            restant -= capital
            lignes.append(LigneAmortissement(numero=numero, date=_ajouter_mois(premiere_echeance, numero - 1),
                                             mensualite=capital + interets, interets=interets, capital=capital, restant=restant))
    total_interets = sum((ligne.interets for ligne in lignes), Decimal("0.00"))
    return Simulation(montant=montant, taux=taux, nb_mois=nb_mois, mensualite=mensualite, total_interets=total_interets,
                      cout_total=montant + total_interets, lignes=tuple(lignes))
