"""Déclencheurs : un événement métier propose une tâche, sans que l'émetteur connaisse le moteur (ADR-0007).

Un déclencheur est un abonné de `core.evenements` : il hérite de sa livraison par abonné, de ses reprises et de sa journalisation.
La proposition est idempotente (clé = nom du déclencheur + identifiant de l'événement) : un événement redistribué ne crée jamais deux tâches.
La condition décide s'il faut réagir ; titre, priorité, délai et charge peuvent dépendre de l'événement.
"""
import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta

from django.apps import apps

from core import evenements
from core.autonomie import action_de
from core.taches import proposer

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Declencheur:
    nom: str
    evenement: str
    action: str
    titre: Callable
    condition: Callable | None = None
    priorite: object = 3
    delai: object = timedelta(0)
    charge: Callable | None = None


_declencheurs: dict[str, Declencheur] = {}


def _valeur(valeur, evenement):
    return valeur(evenement) if callable(valeur) else valeur


def _objet_de(evenement):
    modele = apps.get_model(evenement.objet_type)
    return modele._default_manager.filter(pk=evenement.objet_id).first()


def _reagir(declencheur, evenement):
    if declencheur.condition is not None and not declencheur.condition(evenement):
        return
    objet = _objet_de(evenement)
    if objet is None:
        logger.info("déclencheur %s : objet %s %s introuvable, aucune tâche", declencheur.nom, evenement.objet_type, evenement.objet_id)
        return
    charge = declencheur.charge(evenement) if declencheur.charge else dict(evenement.charge)
    proposer(declencheur.action, evenement.organisation, objet, titre=declencheur.titre(evenement)[:200],
             cle=f"{declencheur.nom}:{evenement.pk}", priorite=_valeur(declencheur.priorite, evenement),
             delai=_valeur(declencheur.delai, evenement), charge=charge, evenement=evenement)


def declencher(nom, *, evenement, action, titre, condition=None, priorite=3, delai=timedelta(0), charge=None):
    """Quand `evenement` est publié, propose une tâche `action`. Le nom est unique ; l'événement et l'action doivent exister."""
    if nom in _declencheurs:
        raise ValueError(f"Un déclencheur nommé « {nom} » existe déjà.")
    evenements.verifier_type(evenement)
    action_de(action)
    declencheur = Declencheur(nom, evenement, action, titre, condition, priorite, delai, charge)
    evenements.abonner(evenement, f"declencheur.{nom}", lambda evenement_recu: _reagir(declencheur, evenement_recu))
    _declencheurs[nom] = declencheur


def declencheurs_actuels():
    return dict(_declencheurs)


def reinitialiser_declencheurs(declencheurs):
    _declencheurs.clear()
    _declencheurs.update(declencheurs)
