"""Machines à états explicites et composables (ADR-0014).

Une machine est une DONNÉE immuable : états, transitions, et pour chaque transition la permission, la garde, l'effet et l'événement publié.
Elle se valide à la construction. `appliquer` décide sans base de données ; `effectuer_transition` persiste le nouvel état et publie
l'événement dans UNE transaction, en relisant l'état sous verrou (jamais d'une copie périmée).

Ce n'est pas un moteur de workflow : aucune exécution différée, aucun parallélisme. Un cycle de vie se compose de petites machines reliées
par des événements (`core.evenements`), pas d'une grande machine.

Ordre des contrôles : transition connue, état de départ permis, permission (agence comprise), garde. Refus par défaut : une transition
protégée exige un utilisateur ET une organisation.
"""
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass

from django.db import transaction

from core.autorisation import peut
from core.evenements import TYPE_VALIDE, publier


class TransitionRefusee(Exception):  # noqa: N818 - nom du domaine : toutes les erreurs ci-dessous en héritent
    """Une transition demandée n'est pas permise."""


class TransitionInconnue(TransitionRefusee):
    pass


class EtatSourceInvalide(TransitionRefusee):
    pass


class PermissionRefusee(TransitionRefusee):
    pass


class GardeRefusee(TransitionRefusee):
    """La règle métier de la transition refuse ; le message dit pourquoi (sans donnée personnelle)."""


@dataclass(frozen=True)
class Transition:
    """`garde(objet, user, contexte)` renvoie un motif de refus ou None ; `effet(objet, contexte)` modifie l'objet et renvoie les champs touchés."""

    nom: str
    sources: tuple
    cible: str
    evenement: str
    permission: str | None = None
    garde: Callable | None = None
    effet: Callable | None = None

    def __post_init__(self):
        if not self.sources:
            raise ValueError(f"La transition « {self.nom} » doit avoir au moins un état source.")
        if not isinstance(self.evenement, str) or not TYPE_VALIDE.match(self.evenement):
            raise ValueError(f"L'événement « {self.evenement} » de la transition « {self.nom} » doit être un fait passé versionné.")


@dataclass(frozen=True)
class ResultatTransition:
    etat_avant: str
    etat_apres: str
    transition: str
    evenement: str


@dataclass(frozen=True)
class MachineAEtats:
    nom: str
    etats: tuple
    initial: str
    transitions: tuple

    def __post_init__(self):
        if self.initial not in self.etats:
            raise ValueError(f"L'état initial « {self.initial} » de la machine « {self.nom} » est absent de ses états.")
        noms = [transition.nom for transition in self.transitions]
        for nom in sorted({nom for nom in noms if noms.count(nom) > 1}):
            raise ValueError(f"Deux transitions portent le nom « {nom} » dans la machine « {self.nom} ».")
        for transition in self.transitions:
            for etat in (*transition.sources, transition.cible):
                if etat not in self.etats:
                    raise ValueError(f"État inconnu « {etat} » dans la transition « {transition.nom} » de la machine « {self.nom} ».")
        inaccessibles = [etat for etat in self.etats if etat not in self._accessibles()]
        if inaccessibles:
            raise ValueError(f"États inaccessibles depuis « {self.initial} » dans la machine « {self.nom} » : {', '.join(inaccessibles)}.")

    def _accessibles(self):
        vus, a_voir = {self.initial}, deque([self.initial])
        while a_voir:
            for transition in self.possibles(a_voir.popleft()):
                if transition.cible not in vus:
                    vus.add(transition.cible)
                    a_voir.append(transition.cible)
        return vus

    def par_nom(self, nom):
        for transition in self.transitions:
            if transition.nom == nom:
                return transition
        raise TransitionInconnue(f"Transition inconnue « {nom} » dans la machine « {self.nom} ».")

    def possibles(self, etat):
        return tuple(transition for transition in self.transitions if etat in transition.sources)

    @property
    def etats_finaux(self):
        return tuple(etat for etat in self.etats if not self.possibles(etat))


def appliquer(machine, etat, nom, *, objet=None, user=None, organisation=None, contexte=None):
    """Décide si la transition `nom` est permise depuis `etat` ; ne touche à rien. Lève une `TransitionRefusee` sinon."""
    transition = machine.par_nom(nom)
    if etat not in transition.sources:
        raise EtatSourceInvalide(f"« {nom} » n'est permise que depuis : {', '.join(transition.sources)} (état actuel : « {etat} »).")
    if transition.permission is not None and (organisation is None or not peut(user, transition.permission, organisation)):
        raise PermissionRefusee(f"Vous n'avez pas le droit d'effectuer « {nom} ».")
    if transition.garde is not None:
        motif = transition.garde(objet, user, dict(contexte or {}))
        if motif:
            raise GardeRefusee(motif)
    return ResultatTransition(etat_avant=etat, etat_apres=transition.cible, transition=nom, evenement=transition.evenement)


def _champs_horodates(objet):
    return [champ.name for champ in objet._meta.concrete_fields if getattr(champ, "auto_now", False)]


def effectuer_transition(machine, objet, champ, nom, *, user, organisation, contexte=None, charge=None, correlation=None):
    """Applique la transition à l'objet : état relu sous verrou, enregistré, événement publié, le tout dans une seule transaction.

    Renvoie (résultat, événement). L'objet reçu n'est pas rafraîchi : le relire si on s'en sert ensuite.
    """
    with transaction.atomic():
        verrouille = type(objet)._default_manager.select_for_update().get(pk=objet.pk)
        avant = getattr(verrouille, champ)
        resultat = appliquer(machine, avant, nom, objet=verrouille, user=user, organisation=organisation, contexte=contexte)
        transition = machine.par_nom(nom)
        touches = list(transition.effet(verrouille, dict(contexte or {})) or ()) if transition.effet else []
        setattr(verrouille, champ, resultat.etat_apres)
        verrouille.save(update_fields=[champ, *touches, *_champs_horodates(verrouille)])
        evenement = publier(resultat.evenement, organisation=organisation, objet=verrouille, acteur=user,
                            charge={**(charge or {}), "transition": nom, "de": avant, "vers": resultat.etat_apres},
                            correlation=correlation)
    return resultat, evenement
