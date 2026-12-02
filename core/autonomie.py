"""Politique d'autonomie : trois niveaux, plafonnés par le risque (ADR-0007 § 5, ADR-0014).

- ASSISTÉ : suggestion seulement ; le système n'exécute jamais, une personne fait puis acquitte (la clôture est vérifiée).
- SEMI-AUTOMATIQUE : le système exécute APRÈS la validation d'une personne autorisée.
- AUTOMATIQUE : le système exécute sans intervention, uniquement pour une action à FAIBLE risque.

Une action financière, juridique, irréversible ou sensible ne dépasse jamais le semi-automatique, quel que soit le réglage de l'agence ;
une action sans exécuteur reste une suggestion. L'agence ne peut que BAISSER le niveau par défaut. Ces règles sont vérifiées à la déclaration
de l'action, au réglage, et encore à l'usage (un réglage trop haut qui s'introduirait en base est ramené au plafond).
"""
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import timedelta
from enum import StrEnum

from django.db import transaction

from core.autorisation import peut
from core.catalogue import TACHES_CONFIGURER, TACHES_VALIDER, TACHES_VALIDER_SENSIBLE
from core.evenements import publier
from core.machine import PermissionRefusee
from core.models import ReglageAutonomie

__all__ = ["ActionDef", "Niveau", "PermissionRefusee", "Risque", "action_de", "actions_actuelles", "enregistrer_action", "niveau_effectif",
           "plafond", "regler_niveau", "reinitialiser_actions"]

CODE_VALIDE = re.compile(r"\A[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)+\Z")


class Niveau(StrEnum):
    ASSISTE = "assiste"
    SEMI_AUTOMATIQUE = "semi_automatique"
    AUTOMATIQUE = "automatique"


_ORDRE = {Niveau.ASSISTE: 0, Niveau.SEMI_AUTOMATIQUE: 1, Niveau.AUTOMATIQUE: 2}


def niveau_connu(valeur):
    try:
        return Niveau(valeur)
    except ValueError:
        raise ValueError(f"Le niveau « {valeur} » n'existe pas : assiste, semi_automatique ou automatique.") from None


@dataclass(frozen=True)
class Risque:
    financier: bool = False
    juridique: bool = False
    irreversible: bool = False
    sensible: bool = False

    @property
    def eleve(self):
        return self.financier or self.juridique or self.irreversible or self.sensible


@dataclass(frozen=True)
class ActionDef:
    """Une action que le moteur sait proposer ; `handler(tache)` l'exécute, `verifier(tache)` renvoie un motif si la clôture n'est pas acquise."""

    code: str
    libelle: str
    risque: Risque
    niveau_defaut: Niveau
    handler: Callable | None = None
    verifier: Callable | None = None
    max_tentatives: int = 3
    delai_validation: timedelta = field(default=timedelta(days=2))

    def __post_init__(self):
        if not CODE_VALIDE.match(self.code or ""):
            raise ValueError(f"Le code d'action « {self.code} » doit ressembler à « conformite.suivre_echeance ».")
        if self.max_tentatives < 1:
            raise ValueError("Une action doit permettre au moins une tentative.")
        if _ORDRE[self.niveau_defaut] > _ORDRE[plafond(self)]:
            raise ValueError(f"Le niveau par défaut de « {self.code} » dépasse son plafond ({plafond(self).value}).")

    @property
    def permission_validation(self):
        return TACHES_VALIDER_SENSIBLE if self.risque.eleve else TACHES_VALIDER


def plafond(action):
    """Niveau maximal admissible : suggestion sans exécuteur ; semi-automatique si le risque est élevé ; sinon automatique."""
    if action.handler is None:
        return Niveau.ASSISTE
    return Niveau.SEMI_AUTOMATIQUE if action.risque.eleve else Niveau.AUTOMATIQUE


_actions: dict[str, ActionDef] = {}


def enregistrer_action(action):
    if action.code in _actions:
        raise ValueError(f"L'action « {action.code} » est déjà enregistrée.")
    _actions[action.code] = action


def action_de(code):
    return _actions[code]


def actions_actuelles():
    return dict(_actions)


def reinitialiser_actions(actions):
    _actions.clear()
    _actions.update(actions)


def niveau_effectif(organisation, action):
    """Niveau appliqué à cette agence : son réglage s'il existe, sinon le défaut ; toujours ramené au plafond de l'action."""
    reglage = ReglageAutonomie.objects.filter(organisation=organisation, code_action=action.code).values_list("niveau", flat=True).first()
    souhaite = niveau_connu(reglage) if reglage else action.niveau_defaut
    return min(souhaite, plafond(action), key=_ORDRE.__getitem__)


def regler_niveau(user, organisation, code, niveau):
    """Règle le niveau d'une action pour l'agence (gérant seulement). Refuse tout niveau au-dessus du plafond ; journalise le changement."""
    action = action_de(code)
    niveau = niveau_connu(niveau)
    if not peut(user, TACHES_CONFIGURER, organisation):
        raise PermissionRefusee("Vous n'avez pas le droit de régler l'autonomie des actions.")
    if _ORDRE[niveau] > _ORDRE[plafond(action)]:
        raise ValueError(f"Le niveau « {niveau.value} » dépasse le plafond de « {code} » ({plafond(action).value}).")
    with transaction.atomic():
        avant = niveau_effectif(organisation, action)
        if avant == niveau:
            return avant
        reglage, _ = ReglageAutonomie.objects.update_or_create(
            organisation=organisation, code_action=code, defaults={"niveau": niveau.value, "modifie_par": user})
        publier("autonomie.reglee.v1", organisation=organisation, objet=reglage, acteur=user,
                charge={"action": code, "avant": avant.value, "apres": niveau.value})
    return niveau
