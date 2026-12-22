"""Lecture de la durée d'un prêt saisie en texte (« 12mois », « 5ans », « 240 ») en nombre entier de mois.

Règle unique du formulaire et des migrations. Une migration ne doit pas dépendre d'un code qui évolue : ce module est court, sans dépendance
au reste de l'application, et ses résultats sont figés par `tests/test_typage_finance_travaux.py`.

Hypothèses métier, À CONFIRMER : un nombre seul est un nombre de MOIS (c'est l'unité de la simulation et des données de démonstration) ;
« an(s) » vaut 12 mois ; une durée en jours n'est pas convertie (ni arrondie ni tronquée) : elle est refusée. Bornes : 1 à 600 mois (50 ans).
Aucune valeur saisie n'est jamais reprise dans un message.
"""
import re

DUREE_MINIMUM_EN_MOIS = 1
DUREE_MAXIMUM_EN_MOIS = 600
MOIS_PAR_AN = 12

MOTIF_ILLISIBLE = "valeur illisible"
MOTIF_HORS_BORNES = "valeur hors des bornes"
MOTIF_ABSENTE = "valeur absente"
MOTIF_UNITE_NON_CONVERTIBLE = "durée en jours ou semaines, non convertible en mois entiers"

_ESPACES = dict.fromkeys(map(ord, "   "))
_DUREE = re.compile(r"\A(\d{1,6})(mois|m|ans|an|a|jours|jour|jrs|jr|j|semaines|semaine|sem)?\Z")
_MOIS = {None, "mois", "m"}
_ANNEES = {"ans", "an", "a"}


def lire_duree_en_mois(valeur):
    """Durée lue (texte ou entier) -> nombre entier de mois entre 1 et 600. Lève ValueError(motif) si elle n'est pas convertible."""
    texte = ("" if valeur is None else str(valeur)).translate(_ESPACES).lower()
    if not texte:
        raise ValueError(MOTIF_ABSENTE)
    lue = _DUREE.match(texte)
    if not lue:
        raise ValueError(MOTIF_ILLISIBLE)
    nombre, unite = int(lue.group(1)), lue.group(2)
    if unite not in _MOIS and unite not in _ANNEES:
        raise ValueError(MOTIF_UNITE_NON_CONVERTIBLE)
    mois = nombre * MOIS_PAR_AN if unite in _ANNEES else nombre
    if not DUREE_MINIMUM_EN_MOIS <= mois <= DUREE_MAXIMUM_EN_MOIS:
        raise ValueError(MOTIF_HORS_BORNES)
    return mois
