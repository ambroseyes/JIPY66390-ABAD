"""Lecture des taux et des montants saisis en texte : règle unique du formulaire, de la commande de contrôle et des migrations (D2).

Une valeur illisible est refusée avec son MOTIF ; jamais la valeur elle-même n'apparaît dans un message ou un journal (elle peut être une
donnée personnelle saisie au mauvais endroit).

Hypothèses métier, à confirmer : un taux est un pourcentage (0 à 100, trois décimales au plus) ; un honoraire ou un montant d'ordre de service
est un montant en euros, positif ou nul (deux décimales au plus, dix chiffres avant la virgule).

Une migration ne doit pas dépendre d'un code qui évolue : ce module est volontairement court, sans dépendance au reste de l'application,
et ses résultats sont figés par `tests/test_taux_et_montants.py`.
"""
import re
from collections import defaultdict
from dataclasses import dataclass, field
from decimal import Decimal

MOTIF_ILLISIBLE = "valeur illisible"
MOTIF_HORS_BORNES = "valeur hors des bornes"
MOTIF_NEGATIF = "montant négatif"
MOTIF_ABSENTE = "valeur absente"

TAUX_MAXIMUM = Decimal("100")
PAS_DU_TAUX = Decimal("0.001")
PAS_DU_MONTANT = Decimal("0.01")
IDENTIFIANTS_AFFICHES = 20

_ESPACES = dict.fromkeys(map(ord, "   "))
_TAUX = re.compile(r"\A\d{1,10}(?:[.,]\d{1,3})?\Z")
_MONTANT = re.compile(r"\A\d{1,10}(?:[.,]\d{1,2})?\Z")
_NEGATIF = re.compile(r"\A-\d")
_SUFFIXES_DU_TAUX = ("%",)
_SUFFIXES_DU_MONTANT = ("euros", "euro", "eur", "€")


def _epurer_la_saisie(valeur, suffixes):
    """Texte sans espaces, en minuscules, sans unité finale ; chaîne vide si la valeur est vide. Lève ILLISIBLE si l'unité est seule."""
    texte = ("" if valeur is None else str(valeur)).translate(_ESPACES).lower()
    for suffixe in suffixes:
        if texte.endswith(suffixe):
            texte = texte[:-len(suffixe)]
            if not texte:
                raise ValueError(MOTIF_ILLISIBLE)
            break
    return texte


def lire_taux(valeur):
    """Taux lu (texte, entier ou décimal) -> `Decimal` à trois décimales entre 0 et 100, ou None si la valeur est vide."""
    texte = _epurer_la_saisie(valeur, _SUFFIXES_DU_TAUX)
    if not texte:
        return None
    if not _TAUX.match(texte):
        raise ValueError(MOTIF_ILLISIBLE)
    taux = Decimal(texte.replace(",", ".")).quantize(PAS_DU_TAUX)
    if taux > TAUX_MAXIMUM:
        raise ValueError(MOTIF_HORS_BORNES)
    return taux


def lire_montant_positif_ou_nul(valeur):
    """Montant en euros lu (texte, entier ou décimal) -> `Decimal` à deux décimales, positif ou nul ; None si la valeur est vide."""
    texte = _epurer_la_saisie(valeur, _SUFFIXES_DU_MONTANT)
    if not texte:
        return None
    if _NEGATIF.match(texte):
        raise ValueError(MOTIF_NEGATIF)
    if not _MONTANT.match(texte):
        raise ValueError(MOTIF_ILLISIBLE)
    return Decimal(texte.replace(",", ".")).quantize(PAS_DU_MONTANT)


@dataclass(frozen=True)
class Colonne:
    nom: str
    lecteur: object
    obligatoire: bool = False


@dataclass(frozen=True)
class Anomalie:
    identifiant: int
    colonne: str
    motif: str


@dataclass(frozen=True)
class Analyse:
    total: int
    convertis: dict = field(default_factory=dict)
    anomalies: list = field(default_factory=list)


def _lire_la_ligne(identifiant, valeurs, colonnes):
    """Les valeurs lues d'une ligne et ses anomalies ; aucune valeur d'origine n'est conservée."""
    lues, anomalies = {}, []
    for colonne, valeur in zip(colonnes, valeurs, strict=True):
        try:
            lue = colonne.lecteur(valeur)
        except ValueError as erreur:
            anomalies.append(Anomalie(identifiant, colonne.nom, str(erreur)))
            continue
        if lue is None and colonne.obligatoire:
            anomalies.append(Anomalie(identifiant, colonne.nom, MOTIF_ABSENTE))
        lues[colonne.nom] = lue
    return lues, anomalies


def analyser(lignes, colonnes):
    """`lignes` : suite de (identifiant, valeur de chaque colonne…). Renvoie l'analyse : valeurs lues des lignes saines, anomalies des autres."""
    convertis, anomalies, total = {}, [], 0
    for identifiant, *valeurs in lignes:
        total += 1
        lues, anomalies_de_la_ligne = _lire_la_ligne(identifiant, valeurs, colonnes)
        if anomalies_de_la_ligne:
            anomalies.extend(anomalies_de_la_ligne)
        else:
            convertis[identifiant] = lues
    return Analyse(total=total, convertis=convertis, anomalies=anomalies)


def resume_des_anomalies(analyse):
    """Texte lisible : lignes examinées, anomalies comptées par colonne et motif, premiers identifiants. Aucune valeur de donnée."""
    groupes = defaultdict(list)
    for anomalie in analyse.anomalies:
        groupes[(anomalie.colonne, anomalie.motif)].append(anomalie.identifiant)
    lignes_en_anomalie = len({a.identifiant for a in analyse.anomalies})
    lignes = [f"{analyse.total} ligne(s) examinée(s), {lignes_en_anomalie} en anomalie."]
    for (colonne, motif), identifiants in sorted(groupes.items()):
        montres = ", ".join(map(str, identifiants[:IDENTIFIANTS_AFFICHES]))
        lignes.append(f"- {colonne} : {motif} : {len(identifiants)} (identifiants : {montres}"
                      f"{', …' if len(identifiants) > IDENTIFIANTS_AFFICHES else ''})")
    return "\n".join(lignes)


def controler_et_normaliser_colonnes(apps, schema_editor, app_label, nom_du_modele, colonnes, migration, reecrire=True):
    """Pour une migration : contrôle les valeurs existantes et REFUSE de continuer s'il en reste une qui n'est pas convertible.

    Rien n'est effacé ni deviné ; le message donne colonnes, motifs et identifiants, jamais les valeurs. Si tout est lisible et `reecrire`,
    les valeurs sont réécrites sous leur forme canonique (« 12.000 », vide -> NULL) pour que le changement de type les convertisse sans erreur.
    """
    modele = apps.get_model(app_label, nom_du_modele)
    base = schema_editor.connection.alias
    analyse = analyser(modele.objects.using(base).order_by("pk").values_list("pk", *[c.nom for c in colonnes]), colonnes)
    if analyse.anomalies:
        raise RuntimeError(
            f"Migration {migration} refusée : des valeurs ne sont pas convertibles, rien n'a été modifié.\n"
            + resume_des_anomalies(analyse)
            + "\nCorriger ces lignes depuis l'application (commande de contrôle : controler_valeurs_financieres), puis relancer.")
    if not reecrire:
        return
    for identifiant, lues in analyse.convertis.items():
        modele.objects.using(base).filter(pk=identifiant).update(
            **{nom: None if valeur is None else format(valeur, "f") for nom, valeur in lues.items()})
