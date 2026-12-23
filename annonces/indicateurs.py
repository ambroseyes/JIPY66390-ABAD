"""Indicateurs du tableau de bord : des chiffres CALCULÉS sur les données de l'agence, chacun menant à un écran où agir (UI-1).

Aucun indicateur décoratif ni non actionnable : les tâches et les alertes de maintenance n'y figurent pas, faute d'écran pour y agir. Les montants sont
des `Decimal` exacts. Un compte sans agence ou sans droit de lecture n'en voit aucun. Le nombre de requêtes ne dépend pas du volume de données.

Définitions : voir la docstring de `tests/test_tableau_de_bord.py`, qui les verrouille une à une.
"""
from dataclasses import dataclass
from decimal import Decimal

from django.db.models import F, Q
from django.urls import reverse

from core.autorisation import peut
from core.catalogue import DONNEES_LIRE, FINANCE_CONSULTER
from core.graphe import biens_visibles
from core.qualite_donnees import HAUTE, analyser_qualite
from core.recherche import baux_arrivant_a_echeance, biens_sans_document
from core.scope import perimetre_de
from md_locative.models import EcheanceLoyer, FICHE_CONTRAT_BAIL_locat
from md_travaux.models import FICHE_DOSSIER_TRAVAUX, FICHE_SINISTRE

NEUTRE, OK, ATTENTION, ALERTE = "neutre", "ok", "attention", "alerte"
HORIZON_BAUX_JOURS = 90
CENTIMES = Decimal("0.01")


@dataclass(frozen=True)
class Indicateur:
    cle: str
    libelle: str
    valeur: int
    detail: str
    url: str
    niveau: str
    montant: Decimal | None = None


def _pluriel(n, singulier, pluriel):
    return f"{n} {singulier if n <= 1 else pluriel}"


def _niveau_si_positif(valeur, niveau):
    return niveau if valeur > 0 else OK


def _loyers(perimetre, aujourd_hui):
    en_retard = EcheanceLoyer.objects.filter(perimetre.q, date_echeance__lt=aujourd_hui, montant_regle__lt=F("montant"))
    restant = sum((montant - regle for montant, regle in en_retard.values_list("montant", "montant_regle")), Decimal(0)).quantize(CENTIMES)
    nombre = en_retard.count()
    ce_mois = EcheanceLoyer.objects.filter(perimetre.q, date_dernier_reglement__year=aujourd_hui.year,
                                           date_dernier_reglement__month=aujourd_hui.month)
    regles = ce_mois.values_list("montant_regle", flat=True)
    total_regle = sum(regles, Decimal(0)).quantize(CENTIMES)
    return (
        Indicateur("loyers_en_retard", "Loyers en retard", nombre, f"{_pluriel(nombre, 'échéance passée non soldée', 'échéances passées non soldées')}",
                   reverse("liste_relances"), _niveau_si_positif(nombre, ALERTE), restant),
        Indicateur("loyers_regles_mois", "Loyers réglés ce mois-ci", len(regles),
                   "Échéances dont le dernier règlement date de ce mois-ci", reverse("liste_baux"), NEUTRE, total_regle))


def construire_indicateurs(user, aujourd_hui) -> tuple:
    """Les indicateurs de l'agence de `user` à la date `aujourd_hui`. Rien sans agence ni droit de lecture."""
    if not peut(user, DONNEES_LIRE):
        return ()
    perimetre = perimetre_de(user)
    biens = biens_visibles(user, avec_propres=False).count()   # « suivis » = cités par une fiche (indicateur validé)
    en_cours = FICHE_CONTRAT_BAIL_locat.objects.filter(perimetre.q, date_debut__lte=aujourd_hui) \
        .filter(Q(date_fin__isnull=True) | Q(date_fin__gte=aujourd_hui)).count()
    a_echeance = len(baux_arrivant_a_echeance(user, aujourd_hui, HORIZON_BAUX_JOURS))
    sinistres = FICHE_SINISTRE.objects.filter(perimetre.q, statut="ouvert").count()
    en_retard = FICHE_DOSSIER_TRAVAUX.objects.filter(perimetre.q, date_fin__lt=aujourd_hui).exclude(statut="terminee").count()
    anomalies = sum(1 for anomalie in analyser_qualite(user, aujourd_hui) if anomalie.gravite == HAUTE)
    sans_document = len(biens_sans_document(user))
    loyers = _loyers(perimetre, aujourd_hui) if peut(user, FINANCE_CONSULTER) else ()   # SEC-04 : les montants de loyers exigent le droit financier
    contexte = reverse("graphe_contexte")
    return (
        Indicateur("biens_suivis", "Biens suivis", biens, "Biens cités par au moins une de vos fiches", reverse("graphe_recherche"), NEUTRE),
        Indicateur("baux_en_cours", "Baux en cours", en_cours, "Début passé, fin absente ou à venir", reverse("liste_baux"), NEUTRE),
        Indicateur("baux_a_echeance", "Baux à échéance", a_echeance, f"Fin dans les {HORIZON_BAUX_JOURS} prochains jours",
                   f"{contexte}?vue=baux", _niveau_si_positif(a_echeance, ATTENTION)),
        *loyers,
        Indicateur("sinistres_ouverts", "Sinistres ouverts", sinistres, "Sinistres non clos", reverse("index_TRAVAUX"), _niveau_si_positif(sinistres, ATTENTION)),
        Indicateur("travaux_en_retard", "Travaux en retard", en_retard, "Dossiers non terminés dont la fin est dépassée", reverse("index_TRAVAUX"),
                   _niveau_si_positif(en_retard, ALERTE)),
        Indicateur("anomalies_donnees", "Anomalies de données", anomalies, "Contrôles de gravité haute à traiter", reverse("graphe_qualite"),
                   _niveau_si_positif(anomalies, ATTENTION)),
        Indicateur("biens_sans_document", "Biens sans document", sans_document, "Biens suivis sans aucun document rattaché",
                   f"{contexte}?vue=sans_document", _niveau_si_positif(sans_document, ATTENTION)),
    )
