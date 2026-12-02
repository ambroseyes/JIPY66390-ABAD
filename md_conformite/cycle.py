"""Cycle de vie d'une échéance de conformité, en machine à états (ADR-0014) : « à faire » <-> « fait ».

Mêmes règles que `views.marquer_echeance_faite` et `views.rouvrir_echeance_conformite`, qui les appliquent encore à la main : cette machine est
DÉFINIE et TESTÉE (`tests/test_machine_etats.py`), pas encore branchée aux vues. Le branchement est un incrément à part, protégé par les tests
existants des vues.

« Fait » dit qu'une échéance SAISIE est faite, jamais que l'obligation est remplie (voir `EcheanceConformite`).
"""
import datetime

from core.catalogue import DONNEES_ECRIRE
from core.machine import MachineAEtats, Transition
from md_conformite.models import EcheanceConformite

MOTIF_DATE_REQUISE = "La date de réalisation est obligatoire."


def _date_requise(objet, user, contexte):
    date = contexte.get("date_realisation")
    valide = isinstance(date, datetime.date) and not isinstance(date, datetime.datetime)
    return None if valide else MOTIF_DATE_REQUISE


def _poser_la_date(objet, contexte):
    objet.date_realisation = contexte["date_realisation"]
    return ("date_realisation",)


def _effacer_la_date(objet, contexte):
    objet.date_realisation = None
    return ("date_realisation",)


MACHINE_ECHEANCE = MachineAEtats(
    nom="echeance_conformite",
    etats=(EcheanceConformite.A_FAIRE, EcheanceConformite.FAIT),
    initial=EcheanceConformite.A_FAIRE,
    transitions=(
        Transition("marquer_faite", (EcheanceConformite.A_FAIRE,), EcheanceConformite.FAIT, "echeance_conformite.faite.v1",
                   permission=DONNEES_ECRIRE, garde=_date_requise, effet=_poser_la_date),
        Transition("rouvrir", (EcheanceConformite.FAIT,), EcheanceConformite.A_FAIRE, "echeance_conformite.rouverte.v1",
                   permission=DONNEES_ECRIRE, effet=_effacer_la_date),
    ),
)
