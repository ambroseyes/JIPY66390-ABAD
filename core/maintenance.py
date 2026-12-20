"""Maintenance : détection de risques sur les données réelles de l'agence (MAINT-1). Lecture seule, bornée à l'agence (`core.scope`).

Quatre natures d'information, JAMAIS mélangées :
- RÈGLE : une condition vraie ou fausse (deux incidents du même type, un dossier en retard). Aucune probabilité n'est calculée.
- STATISTIQUE : un écart à l'ensemble des données de l'agence (méthode de Tukey). REFUSÉE sous un échantillon minimal : on le dit.
- HYPOTHÈSE : une reconduction (la moyenne des années observées). REFUSÉE sous un historique minimal ; ce n'est pas une prédiction.
- MODÈLE PRÉDICTIF : NON FOURNI. Aucune donnée historique réelle n'existe pour en entraîner ou en évaluer un.

Aucun score chiffré : un niveau ordinal (information, attention, élevé) et des facteurs lisibles. Chaque alerte donne ses facteurs, ses données, sa période,
sa méthode, sa confiance (en mots, jamais en pourcentage), ses limites et l'action recommandée. Tous les seuils sont des HYPOTHÈSES métier à valider.

Non évaluable faute de donnée fiable : voir `NON_EVALUABLE` (âge du bâtiment, équipements, garanties, factures, inspections, budgets).
"""
import datetime
import statistics
from dataclasses import dataclass
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db.models import Q

from core.graphe import _est_connecte
from core.scope import utilisateurs_du_perimetre
from md_travaux.models import (
    FICHE_DOSSIER_TRAVAUX,
    FICHE_INTERVENTION,
    FICHE_ORDRE_SERVICE,
    FICHE_SINISTRE,
)

INFORMATION, ATTENTION, ELEVE = "information", "attention", "eleve"
REGLE, STATISTIQUE, HYPOTHESE = "regle", "statistique", "hypothese"
_RANG = {INFORMATION: 0, ATTENTION: 1, ELEVE: 2}

# Seuils : hypothèses métier, à valider avec les gestionnaires.
FENETRE_JOURS = 365
SEUIL_RECURRENCE, SEUIL_RECURRENCE_ELEVEE = 2, 4
JOURS_RETARD_ELEVE = 30
MINIMUM_ECHANTILLON = 12
FACTEUR_TUKEY = 3
MINIMUM_ANNEES, MINIMUM_ORDRES_PREVISION = 3, 6
CENTIMES = Decimal("0.01")
STATUTS_INTERVENTION_OUVERTE = ("prevision", "planifie", "en_cours", "retardee")

CONFIANCE_REGLE = "Règle explicite : la condition est vraie ou fausse, aucune probabilité n'est calculée."
LIMITES_REGLE = "Le seuil est une hypothèse métier non validée ; seules les fiches saisies dans la plateforme sont vues."

NON_EVALUABLE = (
    ("Âge du bâtiment", "aucune année de construction n'est enregistrée"),
    ("Équipements, installations, composants", "les tables d'équipements n'ont pas de propriétaire de ligne : les exploiter ferait fuir des données entre agences"),
    ("Garanties", "aucune garantie d'équipement ou de travaux n'est enregistrée (seul un dépôt de garantie locatif existe)"),
    ("Factures", "aucune facture n'est enregistrée ; les coûts connus sont les ordres de service et les montants des devis"),
    ("Inspections", "aucune inspection n'est enregistrée (l'état des lieux n'a pas d'écran)"),
    ("Budgets", "aucun budget n'est enregistré : un dépassement budgétaire ne peut pas être détecté"),
    ("Modèle prédictif", "aucune donnée historique réelle n'existe pour en entraîner ou en évaluer un ; aucun modèle n'est fourni"),
)


@dataclass(frozen=True)
class Alerte:
    code: str
    niveau: str
    titre: str
    cle: str
    methode: str
    confiance: str
    limites: str
    action: str
    suite: str
    facteurs: tuple
    donnees: tuple
    periode: tuple
    objet: object
    bien: object = None
    categorie: str = ""


@dataclass(frozen=True)
class Insuffisant:
    """Ce qui n'a PAS été calculé, et pourquoi : jamais un résultat de remplacement."""

    sujet: str
    observe: int
    requis: int
    message: str


@dataclass(frozen=True)
class Evaluation:
    alertes: tuple
    insuffisants: tuple
    non_evaluables: tuple


@dataclass(frozen=True)
class PrevisionBudget:
    bien: object
    moyenne: Decimal
    minimum: Decimal
    maximum: Decimal
    annees: tuple
    nombre: int
    methode: str
    texte: str


def _ref(fiche):
    return f"{fiche._meta.label_lower}:{fiche.pk}"


def _alerte(code, niveau, titre, cle, objet, *, bien, categorie="", facteurs, donnees, periode, action, suite, methode=REGLE,
            confiance=CONFIANCE_REGLE, limites=LIMITES_REGLE):
    return Alerte(code=code, niveau=niveau, titre=titre, cle=cle, methode=methode, confiance=confiance, limites=limites, action=action, suite=suite,
                  facteurs=tuple(facteurs), donnees=tuple(donnees), periode=periode, objet=objet, bien=bien, categorie=categorie)


def _recurrences(perimetre, aujourd_hui):
    debut = aujourd_hui - datetime.timedelta(days=FENETRE_JOURS)
    periode = (debut, aujourd_hui)
    alertes, groupes = [], {}
    sinistres = FICHE_SINISTRE.objects.filter(user__in=perimetre, date__gte=debut, date__lte=aujourd_hui).select_related("bien", "type_incident")
    for sinistre in sinistres:
        groupes.setdefault((sinistre.bien_id, sinistre.type_incident_id), []).append(sinistre)
    for (bien_id, type_id), liste in groupes.items():
        if len(liste) >= SEUIL_RECURRENCE:
            niveau = ELEVE if len(liste) >= SEUIL_RECURRENCE_ELEVEE else ATTENTION
            alertes.append(_alerte(
                "incidents_repetitifs", niveau, f"{len(liste)} incidents « {liste[0].type_incident.designation} » en {FENETRE_JOURS} jours",
                f"incidents:{bien_id}:{type_id}", liste[0].bien, bien=liste[0].bien, categorie=liste[0].type_incident.designation,
                facteurs=(("Incidents du même type sur le bien", str(len(liste))), ("Fenêtre observée", f"{FENETRE_JOURS} jours"),
                          ("Seuil de récurrence (hypothèse)", str(SEUIL_RECURRENCE))),
                donnees=[_ref(sinistre) for sinistre in liste], periode=periode, suite="inspection",
                action="Faire inspecter le bien pour trouver la cause commune avant un nouvel incident."))
    dossiers = FICHE_DOSSIER_TRAVAUX.objects.filter(user__in=perimetre, bien__isnull=False, date_deb__gte=debut, date_deb__lte=aujourd_hui) \
        .select_related("bien", "type_travaux")
    groupes = {}
    for dossier in dossiers:
        groupes.setdefault((dossier.bien_id, dossier.type_travaux_id), []).append(dossier)
    for (bien_id, type_id), liste in groupes.items():
        if len(liste) >= SEUIL_RECURRENCE:
            niveau = ELEVE if len(liste) >= SEUIL_RECURRENCE_ELEVEE else ATTENTION
            alertes.append(_alerte(
                "reparations_recurrentes", niveau, f"{len(liste)} dossiers de travaux « {liste[0].type_travaux.designation} » en {FENETRE_JOURS} jours",
                f"travaux_recurrents:{bien_id}:{type_id}", liste[0].bien, bien=liste[0].bien, categorie=liste[0].type_travaux.designation,
                facteurs=(("Dossiers du même type sur le bien", str(len(liste))), ("Fenêtre observée", f"{FENETRE_JOURS} jours"),
                          ("Seuil de récurrence (hypothèse)", str(SEUIL_RECURRENCE))),
                donnees=[_ref(dossier) for dossier in liste], periode=periode, suite="plan",
                action="Étudier un remplacement ou une réparation de fond plutôt qu'une réparation répétée."))
    return alertes


def _niveau_retard(jours):
    return ELEVE if jours > JOURS_RETARD_ELEVE else ATTENTION


def _retards(perimetre, aujourd_hui):
    alertes = []
    en_retard = FICHE_DOSSIER_TRAVAUX.objects.filter(user__in=perimetre, date_fin__lt=aujourd_hui).exclude(statut="terminee") \
        .select_related("bien", "type_travaux")
    for dossier in en_retard:
        jours = (aujourd_hui - dossier.date_fin).days
        alertes.append(_alerte(
            "travaux_en_retard", _niveau_retard(jours), f"Dossier de travaux en retard de {jours} jours", f"retard_dossier:{dossier.pk}", dossier, bien=dossier.bien,
            categorie=dossier.type_travaux.designation, facteurs=(("Jours de retard", str(jours)), ("Fin prévue", f"{dossier.date_fin:%d/%m/%Y}"), ("Statut", dossier.statut)),
            donnees=[_ref(dossier)], periode=(dossier.date_fin, aujourd_hui), suite="tache",
            action="Contacter l'intervenant, fixer une nouvelle date ou clore le dossier."))
    interventions = FICHE_INTERVENTION.objects.filter(
        dossier_travaux__user__in=perimetre, sinistre__user__in=perimetre, statut__in=STATUTS_INTERVENTION_OUVERTE, date_interv__lt=aujourd_hui) \
        .select_related("dossier_travaux__bien", "sinistre__bien", "lieu_interv_bien")
    for intervention in interventions:
        jours = (aujourd_hui - intervention.date_interv).days
        bien = intervention.lieu_interv_bien or intervention.dossier_travaux.bien or intervention.sinistre.bien
        alertes.append(_alerte(
            "intervention_en_retard", _niveau_retard(jours), f"Intervention en retard de {jours} jours", f"retard_intervention:{intervention.pk}", intervention, bien=bien,
            facteurs=(("Jours de retard", str(jours)), ("Date prévue", f"{intervention.date_interv:%d/%m/%Y}"), ("Statut", intervention.statut)),
            donnees=[_ref(intervention)], periode=(intervention.date_interv, aujourd_hui), suite="intervention",
            action="Replanifier l'intervention ou la marquer comme faite ou annulée."))
    return alertes


def _ordres(perimetre):
    return FICHE_ORDRE_SERVICE.objects.filter(user__in=perimetre, dossier_travaux__user__in=perimetre, sinistre__user__in=perimetre) \
        .select_related("dossier_travaux__bien", "sinistre__bien")


def _seuil_tukey(valeurs, sujet, unite):
    """Le seuil (nombre) ou, à sa place, ce qui manque (`Insuffisant`). Refuse sous l'échantillon minimal et quand tout est identique."""
    if len(valeurs) < MINIMUM_ECHANTILLON:
        return Insuffisant(sujet, len(valeurs), MINIMUM_ECHANTILLON,
                           f"Échantillon insuffisant : {len(valeurs)} {unite} observés, {MINIMUM_ECHANTILLON} requis. Aucune détection n'est faite.")
    q1, _, q3 = statistics.quantiles(valeurs, n=4, method="inclusive")
    if q3 == q1:
        return Insuffisant(sujet, len(valeurs), MINIMUM_ECHANTILLON,
                           "Variabilité insuffisante : les valeurs sont presque identiques, aucun seuil d'anomalie ne peut être défini.")
    return q3 + FACTEUR_TUKEY * (q3 - q1)


def _confiance_statistique(n, unite):
    return (f"Échantillon de {n} {unite} de l'agence ; méthode de Tukey (Q3 + {FACTEUR_TUKEY} × écart interquartile). "
            "Un petit échantillon peut produire de fausses alertes ou en manquer.")


def _statistiques(perimetre, aujourd_hui):
    alertes, insuffisants = [], []
    ordres = list(_ordres(perimetre))
    seuil = _seuil_tukey([float(ordre.montant_os) for ordre in ordres], "dépenses anormales", "ordres de service")
    if isinstance(seuil, Insuffisant):
        insuffisants.append(seuil)
    else:
        for ordre in ordres:
            if float(ordre.montant_os) > seuil:
                bien = ordre.dossier_travaux.bien or ordre.sinistre.bien
                alertes.append(_alerte(
                    "depense_anormale", ATTENTION, f"Ordre de service de {ordre.montant_os} € bien au-dessus des autres", f"depense:{ordre.pk}", ordre, bien=bien,
                    facteurs=(("Montant", f"{ordre.montant_os} €"), ("Seuil de l'agence", f"{seuil:.2f} €")), donnees=[_ref(ordre)],
                    periode=(min(autre_ordre.date_creation for autre_ordre in ordres), aujourd_hui), suite="devis", methode=STATISTIQUE,
                    confiance=_confiance_statistique(len(ordres), "ordres de service"),
                    limites="Compare seulement aux ordres de service de l'agence, sans tenir compte de la nature des travaux.",
                    action="Vérifier le devis et la facture correspondants avant paiement."))
    termines = list(FICHE_DOSSIER_TRAVAUX.objects.filter(user__in=perimetre, statut="terminee").select_related("bien"))
    durees = [(dossier.date_fin - dossier.date_deb).days for dossier in termines]
    seuil = _seuil_tukey(durees, "délais anormaux", "dossiers terminés")
    if isinstance(seuil, Insuffisant):
        insuffisants.append(seuil)
    else:
        for dossier, duree in zip(termines, durees, strict=True):
            if duree > seuil:
                alertes.append(_alerte(
                    "delai_anormal", INFORMATION, f"Dossier terminé après {duree} jours, bien plus long que les autres", f"delai:{dossier.pk}", dossier, bien=dossier.bien,
                    facteurs=(("Durée", f"{duree} jours"), ("Seuil de l'agence", f"{seuil:.0f} jours")), donnees=[_ref(dossier)],
                    periode=(dossier.date_deb, dossier.date_fin), suite="tache", methode=STATISTIQUE,
                    confiance=_confiance_statistique(len(termines), "dossiers terminés"),
                    limites="Une durée longue peut être normale pour de gros travaux ; la nature des travaux n'est pas comparée.",
                    action="Comprendre la cause du délai pour mieux planifier les prochains travaux."))
    return alertes, insuffisants


def _evaluer(perimetre, aujourd_hui):
    alertes, insuffisants = _statistiques(perimetre, aujourd_hui)
    alertes = [*_recurrences(perimetre, aujourd_hui), *_retards(perimetre, aujourd_hui), *alertes]
    alertes.sort(key=lambda alerte: (-_RANG[alerte.niveau], alerte.code, alerte.cle))
    return Evaluation(tuple(alertes), tuple(insuffisants), NON_EVALUABLE)


def evaluer(user, aujourd_hui) -> Evaluation:
    """Alertes et manques de données de l'agence de `user`. Rien pour un utilisateur absent ou anonyme."""
    if not _est_connecte(user):
        return Evaluation((), (), NON_EVALUABLE)
    return _evaluer(utilisateurs_du_perimetre(user), aujourd_hui)


def evaluer_organisation(organisation, aujourd_hui) -> Evaluation:
    """Alertes d'une agence, sans utilisateur courant : sert à vérifier la clôture d'une tâche (recalcul). Rien si l'agence est absente."""
    if organisation is None:
        return Evaluation((), (), NON_EVALUABLE)
    return _evaluer(get_user_model().objects.filter(membre__organisation=organisation), aujourd_hui)


def niveau_par_bien(alertes) -> dict:
    """Niveau ordinal le plus élevé par bien. Un bien sans alerte n'a AUCUN niveau : l'absence d'alerte n'est pas une garantie."""
    niveaux = {}
    for alerte in alertes:
        if alerte.bien is not None and _RANG[alerte.niveau] >= _RANG[niveaux.get(alerte.bien.pk, INFORMATION)]:
            niveaux[alerte.bien.pk] = alerte.niveau
    return niveaux


def prevision_budget(user, bien, aujourd_hui):
    """Hypothèse de reconduction : moyenne des totaux annuels d'ordres de service sur les années COMPLÈTES observées. Refusée sous 3 années et 6 ordres."""
    manque = Insuffisant("budget annuel", 0, MINIMUM_ANNEES, "Historique insuffisant : aucune prévision n'est faite.")
    if bien is None or not _est_connecte(user):
        return manque
    ordres = _ordres(utilisateurs_du_perimetre(user)).filter(Q(dossier_travaux__bien=bien) | Q(sinistre__bien=bien),
                                                              date_creation__year__lt=aujourd_hui.year)
    totaux, nombre = {}, 0
    for ordre in ordres:
        totaux[ordre.date_creation.year] = totaux.get(ordre.date_creation.year, Decimal(0)) + ordre.montant_os
        nombre += 1
    if len(totaux) < MINIMUM_ANNEES or nombre < MINIMUM_ORDRES_PREVISION:
        return Insuffisant("budget annuel", len(totaux), MINIMUM_ANNEES,
                           f"Historique insuffisant : {len(totaux)} années complètes et {nombre} ordres de service observés, "
                           f"{MINIMUM_ANNEES} années et {MINIMUM_ORDRES_PREVISION} ordres requis. Aucune prévision n'est faite.")
    valeurs = list(totaux.values())
    return PrevisionBudget(
        bien=bien, moyenne=(sum(valeurs, Decimal(0)) / len(valeurs)).quantize(CENTIMES), minimum=min(valeurs).quantize(CENTIMES),
        maximum=max(valeurs).quantize(CENTIMES), annees=tuple(sorted(totaux)), nombre=nombre, methode=HYPOTHESE,
        texte="Hypothèse : les dépenses annuelles futures ressemblent à la moyenne des années observées ; ce n'est pas une prédiction statistique.")
