"""Règle unique de lecture des montants d'une opération diverse (débit, crédit).

Trois usages, une seule règle : le formulaire (saisie), la commande de contrôle d'une base et la migration qui convertit le texte en
décimal. Une valeur illisible est refusée avec son MOTIF ; jamais la valeur elle-même n'apparaît dans un message ou un journal
(elle peut être une donnée personnelle saisie au mauvais endroit).

Une migration ne doit pas dépendre d'un code qui évolue : ce module est volontairement court, sans dépendance au reste de l'application,
et ses résultats sont figés par `tests/test_montants_operations.py`.
"""
import re
from dataclasses import dataclass, field
from decimal import Decimal

MOTIF_ILLISIBLE = "montant illisible"
MOTIF_NUL = "montant nul"
MOTIF_DEUX = "deux montants"
MOTIF_AUCUN = "aucun montant"

CENTIMES = Decimal("0.01")
MONTANT = re.compile(r"\A\d{1,10}(?:[.,]\d{1,2})?\Z")
ESPACES_DE_MILLIERS = dict.fromkeys(map(ord, " \u00a0\u202f"))   # espace, insécable, insécable fine
ANOMALIES_AFFICHEES = 20


@dataclass(frozen=True)
class Anomalie:
    identifiant: int
    motif: str


@dataclass(frozen=True)
class Analyse:
    total: int
    convertis: dict = field(default_factory=dict)
    anomalies: list = field(default_factory=list)


def lire_montant_strictement_positif(valeur):
    """Montant lu (texte, entier ou décimal) -> `Decimal` à deux décimales, ou None si la valeur est vide.

    Lève `ValueError(MOTIF_ILLISIBLE)` pour tout ce qui n'est pas un nombre positif de 10 chiffres et 2 décimales au plus,
    et `ValueError(MOTIF_NUL)` pour zéro. Le message ne contient jamais la valeur reçue.
    """
    texte = ("" if valeur is None else str(valeur)).translate(ESPACES_DE_MILLIERS)
    if not texte:
        return None
    if not MONTANT.match(texte):
        raise ValueError(MOTIF_ILLISIBLE)
    montant = Decimal(texte.replace(",", ".")).quantize(CENTIMES)
    if montant <= 0:
        raise ValueError(MOTIF_NUL)
    return montant


def _evaluer_la_ligne(identifiant, debit, credit):
    """Le motif d'anomalie d'une ligne, ou None ; renvoie aussi les montants lus."""
    try:
        lu_debit, lu_credit = lire_montant_strictement_positif(debit), lire_montant_strictement_positif(credit)
    except ValueError as erreur:
        return Anomalie(identifiant, str(erreur)), None
    if lu_debit is not None and lu_credit is not None:
        return Anomalie(identifiant, MOTIF_DEUX), None
    if lu_debit is None and lu_credit is None:
        return Anomalie(identifiant, MOTIF_AUCUN), None
    return None, (lu_debit, lu_credit)


def analyser(lignes):
    """`lignes` : suite de (identifiant, débit, crédit). Renvoie l'analyse : montants lus des lignes saines, anomalies des autres."""
    convertis, anomalies, total = {}, [], 0
    for identifiant, debit, credit in lignes:
        total += 1
        anomalie, montants = _evaluer_la_ligne(identifiant, debit, credit)
        if anomalie is not None:
            anomalies.append(anomalie)
        else:
            convertis[identifiant] = montants
    return Analyse(total=total, convertis=convertis, anomalies=anomalies)


def resume_des_anomalies(analyse):
    """Texte lisible : nombre de lignes, motifs comptés, premiers identifiants. Aucune valeur de donnée."""
    motifs = {}
    for anomalie in analyse.anomalies:
        motifs.setdefault(anomalie.motif, []).append(anomalie.identifiant)
    lignes = [f"{analyse.total} opération(s) examinée(s), {len(analyse.anomalies)} en anomalie."]
    for motif, identifiants in sorted(motifs.items()):
        lignes.append(f"- {motif} : {len(identifiants)} (identifiants : {', '.join(map(str, identifiants[:ANOMALIES_AFFICHEES]))}"
                      f"{', …' if len(identifiants) > ANOMALIES_AFFICHEES else ''})")
    return "\n".join(lignes)
