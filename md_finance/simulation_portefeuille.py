"""Simulation de portefeuille immobilier (INV-18) : calcul pur, aucune lecture ni écriture en base, aucune écriture comptable.

Séparation stricte : les HYPOTHÈSES (`Hypotheses` et ses scénarios) sont saisies ; les RÉSULTATS (`Resultat`) en sont calculés ; les écritures réelles du
grand livre (`md_cptable`) n'ont aucun lien avec ce module, qui n'importe aucun modèle. `Resultat.ecritures_reelles` vaut toujours `False`.

Flux mensuels (euros, mois 1 = premier mois après `depart`) : loyers − charges − mensualités des prêts existants et nouveaux ± achats, cessions, travaux,
financements. Un loyer ou des charges de base sont des hypothèses de départ SAISIES, jamais lues dans le grand livre. Un financement d'achat est un prêt à taux
fixe calculé par `md_finance.simulation.simuler_pret` ; indicatif, hors assurance et garantie. Aucune fiscalité, aucune indexation, aucune conversion de devise.
"""
from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from md_finance.simulation import _ajouter_mois, simuler_pret   # même règle de calendrier que le simulateur de prêt

ZERO = Decimal("0.00")
CENTIMES = Decimal("0.01")
CENT = Decimal("100")
HORIZON_MAXIMAL = 120
MESSAGE_LIBELLE = "Le libellé du scénario est obligatoire (100 caractères au plus)."


def _arrondi(valeur: Decimal) -> Decimal:
    return valeur.quantize(CENTIMES, rounding=ROUND_HALF_UP)


def _montant(valeur, nom, *, strict=False):
    if not isinstance(valeur, Decimal) or not valeur.is_finite():
        raise ValueError(f"{nom} : un montant décimal est attendu.")
    if valeur < 0 or (strict and valeur == 0):
        raise ValueError(f"{nom} : le montant doit être {'strictement positif' if strict else 'positif ou nul'}.")
    if valeur != _arrondi(valeur):
        raise ValueError(f"{nom} : au plus deux décimales.")
    return valeur


def _pourcentage(valeur, nom):
    if not isinstance(valeur, Decimal) or not valeur.is_finite() or not 0 <= valeur <= 100:
        raise ValueError(f"{nom} : un pourcentage entre 0 et 100 est attendu.")
    return valeur


def _libelle(texte):
    if not isinstance(texte, str) or not texte.strip() or len(texte.strip()) > 100:
        raise ValueError(MESSAGE_LIBELLE)


@dataclass(frozen=True)
class Achat:
    libelle: str
    mois: int
    prix: Decimal
    frais_pct: Decimal
    apport: Decimal
    loyer_mensuel: Decimal
    charges_mensuelles: Decimal
    taux: Decimal
    duree_mois: int
    type: str = "achat"


@dataclass(frozen=True)
class Cession:
    libelle: str
    mois: int
    prix_vente: Decimal
    frais_pct: Decimal
    capital_restant_du: Decimal
    loyer_mensuel_perdu: Decimal
    charges_mensuelles_perdues: Decimal = ZERO
    mensualite_supprimee: Decimal = ZERO
    type: str = "cession"


@dataclass(frozen=True)
class Financement:
    libelle: str
    mois: int
    montant: Decimal
    taux: Decimal
    duree_mois: int
    type: str = "financement"


@dataclass(frozen=True)
class Travaux:
    libelle: str
    mois: int
    cout: Decimal
    mois_indisponibilite: int
    loyer_mensuel_perdu: Decimal
    type: str = "travaux"


@dataclass(frozen=True)
class Vacance:
    libelle: str
    mois: int
    nb_mois: int
    loyer_mensuel_perdu: Decimal
    type: str = "vacance"


@dataclass(frozen=True)
class Hypotheses:
    depart: date
    horizon_mois: int
    loyers_mensuels: Decimal
    charges_mensuelles: Decimal
    mensualites_mensuelles: Decimal
    scenarios: tuple = ()


@dataclass(frozen=True)
class LigneMois:
    numero: int
    loyers: Decimal
    charges: Decimal
    mensualites: Decimal
    operations: Decimal          # achats, cessions, travaux, financements (net)
    flux_net: Decimal
    cumul: Decimal


@dataclass(frozen=True)
class Impact:
    libelle: str
    type: str
    flux_total: Decimal          # somme des flux de CE scénario sur l'horizon (les impacts s'additionnent au total)
    dette_residuelle: Decimal    # capital restant dû à la fin de l'horizon (prêts de ce scénario)


@dataclass(frozen=True)
class Resultat:
    hypotheses: Hypotheses
    mois: tuple
    impacts: tuple
    flux_base_total: Decimal
    flux_total: Decimal
    tresorerie_minimale: Decimal
    ecritures_reelles: bool = field(default=False, init=False)
    avertissements: tuple = ()


def _verifier_mois(numero, horizon, nom="mois"):
    if not isinstance(numero, int) or isinstance(numero, bool) or not 1 <= numero <= horizon:
        raise ValueError(f"Le {nom} doit être compris entre 1 et {horizon} (horizon de la simulation).")


def _pret(depart, mois, montant, taux, duree):
    """Prêt à taux fixe dont la première échéance tombe le mois suivant `mois` ; `ValueError` si taux, durée ou date sont hors bornes."""
    return simuler_pret(montant, taux, duree, _ajouter_mois(depart, mois))


def _flux_vides(horizon):
    return [ZERO] * (horizon + 1)


def _ajouter(flux, mois, montant):
    if mois < len(flux):
        flux[mois] = flux[mois] + montant


def _mensualites(flux, simulation, premier_mois):
    for ligne in simulation.lignes:
        _ajouter(flux, premier_mois + ligne.numero - 1, -ligne.mensualite)


def _dette_a(simulation, premier_mois, horizon):
    payees = [ligne for ligne in simulation.lignes if premier_mois + ligne.numero - 1 <= horizon]
    return payees[-1].restant if payees else simulation.montant


def _flux_achat(a, h):
    _verifier_mois(a.mois, h.horizon_mois)
    prix, apport = _montant(a.prix, "Prix", strict=True), _montant(a.apport, "Apport")
    frais = _arrondi(prix * _pourcentage(a.frais_pct, "Frais") / CENT)
    emprunt = prix + frais - apport
    if emprunt < 0:
        raise ValueError("L'apport dépasse le coût total de l'achat (prix et frais).")
    _montant(a.loyer_mensuel, "Loyer"), _montant(a.charges_mensuelles, "Charges")
    loyers, charges, operations = _flux_vides(h.horizon_mois), _flux_vides(h.horizon_mois), _flux_vides(h.horizon_mois)
    mensualites, dette = _flux_vides(h.horizon_mois), ZERO
    _ajouter(operations, a.mois, -(prix + frais))
    if emprunt > 0:
        pret = _pret(h.depart, a.mois, emprunt, a.taux, a.duree_mois)
        _ajouter(operations, a.mois, emprunt)
        _mensualites(mensualites, pret, a.mois + 1)
        dette = _dette_a(pret, a.mois + 1, h.horizon_mois)
    for mois in range(a.mois + 1, h.horizon_mois + 1):
        _ajouter(loyers, mois, a.loyer_mensuel)
        _ajouter(charges, mois, -a.charges_mensuelles)
    return loyers, charges, mensualites, operations, dette


def _flux_cession(c, h):
    _verifier_mois(c.mois, h.horizon_mois)
    prix, dette = _montant(c.prix_vente, "Prix de vente", strict=True), _montant(c.capital_restant_du, "Capital restant dû")
    net = prix - _arrondi(prix * _pourcentage(c.frais_pct, "Frais") / CENT) - dette
    loyers, charges, mensualites, operations = (_flux_vides(h.horizon_mois) for _ in range(4))
    _ajouter(operations, c.mois, net)
    for mois in range(c.mois + 1, h.horizon_mois + 1):
        _ajouter(loyers, mois, -_montant(c.loyer_mensuel_perdu, "Loyer perdu"))
        _ajouter(charges, mois, _montant(c.charges_mensuelles_perdues, "Charges évitées"))
        _ajouter(mensualites, mois, _montant(c.mensualite_supprimee, "Mensualité supprimée"))
    return loyers, charges, mensualites, operations, ZERO


def _flux_financement(f, h):
    _verifier_mois(f.mois, h.horizon_mois)
    pret = _pret(h.depart, f.mois, _montant(f.montant, "Montant", strict=True), f.taux, f.duree_mois)
    loyers, charges, mensualites, operations = (_flux_vides(h.horizon_mois) for _ in range(4))
    _ajouter(operations, f.mois, f.montant)
    _mensualites(mensualites, pret, f.mois + 1)
    return loyers, charges, mensualites, operations, _dette_a(pret, f.mois + 1, h.horizon_mois)


def _flux_travaux(t, h):
    _verifier_mois(t.mois, h.horizon_mois)
    if not isinstance(t.mois_indisponibilite, int) or not 0 <= t.mois_indisponibilite <= HORIZON_MAXIMAL:
        raise ValueError("La durée d'indisponibilité doit être un nombre de mois entre 0 et 120.")
    loyers, charges, mensualites, operations = (_flux_vides(h.horizon_mois) for _ in range(4))
    _ajouter(operations, t.mois, -_montant(t.cout, "Coût des travaux", strict=True))
    for mois in range(t.mois, t.mois + t.mois_indisponibilite):
        _ajouter(loyers, mois, -_montant(t.loyer_mensuel_perdu, "Loyer perdu"))
    return loyers, charges, mensualites, operations, ZERO


def _flux_vacance(v, h):
    _verifier_mois(v.mois, h.horizon_mois, "mois de début")
    if not isinstance(v.nb_mois, int) or not 1 <= v.nb_mois <= HORIZON_MAXIMAL:
        raise ValueError("La durée de vacance doit être un nombre de mois entre 1 et 120.")
    loyers, charges, mensualites, operations = (_flux_vides(h.horizon_mois) for _ in range(4))
    for mois in range(v.mois, v.mois + v.nb_mois):
        _ajouter(loyers, mois, -_montant(v.loyer_mensuel_perdu, "Loyer perdu", strict=True))
    return loyers, charges, mensualites, operations, ZERO


_CALCULS = {"achat": _flux_achat, "cession": _flux_cession, "financement": _flux_financement,
            "travaux": _flux_travaux, "vacance": _flux_vacance}


def _verifier_hypotheses(h):
    if not isinstance(h.horizon_mois, int) or not 1 <= h.horizon_mois <= HORIZON_MAXIMAL:
        raise ValueError(f"L'horizon doit être compris entre 1 et {HORIZON_MAXIMAL} mois.")
    _montant(h.loyers_mensuels, "Loyers de base"), _montant(h.charges_mensuelles, "Charges de base")
    _montant(h.mensualites_mensuelles, "Mensualités de base")
    for scenario in h.scenarios:
        if getattr(scenario, "type", None) not in _CALCULS:
            raise ValueError("Type de scénario inconnu.")
        _libelle(scenario.libelle)


def simuler_portefeuille(hypotheses: Hypotheses) -> Resultat:
    """Projette les flux mensuels du portefeuille et l'impact de chaque scénario. Lève `ValueError` (message lisible, sans valeur saisie) si une hypothèse est invalide."""
    _verifier_hypotheses(hypotheses)
    horizon = hypotheses.horizon_mois
    resultats = [(s, _CALCULS[s.type](s, hypotheses)) for s in hypotheses.scenarios]
    lignes, cumul, minimum, flux_base = [], ZERO, None, ZERO
    for numero in range(1, horizon + 1):
        base = (hypotheses.loyers_mensuels, -hypotheses.charges_mensuelles, -hypotheses.mensualites_mensuelles)
        flux_base += sum(base, ZERO)
        loyers = hypotheses.loyers_mensuels + sum((r[0][numero] for _, r in resultats), ZERO)
        charges = hypotheses.charges_mensuelles - sum((r[1][numero] for _, r in resultats), ZERO)
        mensualites = hypotheses.mensualites_mensuelles - sum((r[2][numero] for _, r in resultats), ZERO)
        operations = sum((r[3][numero] for _, r in resultats), ZERO)
        net = loyers - charges - mensualites + operations
        cumul += net
        minimum = cumul if minimum is None else min(minimum, cumul)
        lignes.append(LigneMois(numero, loyers, charges, mensualites, operations, net, cumul))
    impacts = tuple(Impact(s.libelle.strip(), s.type, sum((sum(r[i][1:], ZERO) for i in (0, 1, 2, 3)), ZERO), r[4]) for s, r in resultats)
    avertissements = ("Hypothèses de départ saisies : elles ne sont pas lues dans le grand livre.",
                      "Indicatif : hors fiscalité, indexation, assurance et conversion de devise.")
    return Resultat(hypotheses=hypotheses, mois=tuple(lignes), impacts=impacts, flux_base_total=flux_base,
                    flux_total=cumul, tresorerie_minimale=minimum, avertissements=avertissements)
