"""Événements métier : publication dans la transaction, distribution à des abonnés composables (ADR-0007).

Un événement est un FAIT PASSÉ (`echeance_conformite.faite.v1`). Un module le publie ; d'autres s'y abonnent ; aucun ne s'importe.
Chaque abonné a sa propre livraison : un abonné en échec ne bloque ni les autres ni l'événement, ses écritures sont annulées, son erreur
est notée par sa classe seulement (jamais son message : il pourrait contenir une donnée personnelle).

Garanties : publication tout ou rien avec le changement d'état (exigée dans une transaction) ; distribution au moins une fois ; un abonné qui
n'écrit qu'en base est exécuté exactement une fois (son écriture et sa livraison sont validées ensemble). Un effet externe (courriel) peut être
rejoué si le processus s'arrête entre l'effet et la validation : un tel abonné doit être idempotent.
Les actions financières, juridiques ou irréversibles ne partent jamais seules : un abonné y PROPOSE (tâche, brouillon), une personne valide.
"""
import json
import logging
import re
from collections.abc import Callable
from dataclasses import dataclass

from django.db import connection, transaction
from django.db.models import F
from django.utils import timezone

from core.models import EvenementMetier, LivraisonEvenement

logger = logging.getLogger(__name__)

TYPE_VALIDE = re.compile(r"\A[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)+\.v[0-9]+\Z")
MAX_TENTATIVES = 5
LONGUEUR_ERREUR = 100


@dataclass(frozen=True)
class Abonne:
    nom: str
    type_evenement: str
    action: Callable[[EvenementMetier], None]


@dataclass(frozen=True)
class ResumeDistribution:
    evenements: int
    livrees: int
    echecs: int


_abonnes: dict[str, Abonne] = {}


def verifier_type(type_evenement):
    if not isinstance(type_evenement, str) or not TYPE_VALIDE.match(type_evenement):
        raise ValueError(f"Le type d'événement « {type_evenement} » doit être un fait passé versionné, comme « bail.signe.v1 ».")


def abonner(type_evenement, nom, action):
    """Inscrit `action(evenement)` aux événements de ce type. Le nom identifie la livraison : il est unique."""
    verifier_type(type_evenement)
    if nom in _abonnes:
        raise ValueError(f"Un abonné nommé « {nom} » existe déjà.")
    _abonnes[nom] = Abonne(nom, type_evenement, action)


def desabonner(nom):
    _abonnes.pop(nom, None)


def abonnes_actuels():
    """Copie du registre (pour les tests : sauvegarder puis restaurer)."""
    return dict(_abonnes)


def reinitialiser_abonnes(abonnes):
    _abonnes.clear()
    _abonnes.update(abonnes)


def _charge_valide(charge):
    if charge is None:
        return {}
    try:
        if not isinstance(charge, dict):
            raise TypeError
        json.dumps(charge)
    except (TypeError, ValueError):
        raise ValueError("La charge d'un événement doit être un dictionnaire sérialisable en JSON.") from None
    return charge


def publier(type_evenement, *, organisation, objet, acteur=None, charge=None, correlation=None):
    """Écrit l'événement dans la table de sortie. À appeler DANS la transaction du changement d'état : tout ou rien."""
    verifier_type(type_evenement)
    if organisation is None:
        raise ValueError("Un événement porte toujours une organisation.")
    charge = _charge_valide(charge)
    if not connection.in_atomic_block:
        raise RuntimeError("Un événement se publie dans la transaction du changement d'état qu'il annonce.")
    champs = {"correlation": correlation} if correlation is not None else {}
    return EvenementMetier.objects.create(
        type=type_evenement, organisation=organisation, objet_type=objet._meta.label_lower, objet_id=str(objet.pk),
        acteur=acteur if getattr(acteur, "is_authenticated", False) else None, charge=charge, **champs)


def _livraison_terminee(livraison):
    return livraison.livree_le is not None or livraison.tentatives >= MAX_TENTATIVES


def _livrer(abonne, evenement, livraison):
    """Exécute un abonné ; vrai s'il a réussi. Ses écritures et sa livraison sont validées ensemble, ou annulées ensemble."""
    try:
        with transaction.atomic():
            abonne.action(evenement)
            livraison.livree_le = timezone.now()
            livraison.save(update_fields=["livree_le"])
    except Exception as erreur:  # noqa: BLE001 - un abonné défaillant ne doit bloquer ni les autres ni l'événement ; l'erreur est notée
        LivraisonEvenement.objects.filter(pk=livraison.pk).update(
            tentatives=F("tentatives") + 1, derniere_erreur=type(erreur).__name__[:LONGUEUR_ERREUR])
        livraison.refresh_from_db()
        logger.warning("abonné %s en échec sur l'événement %s (%s)", abonne.nom, evenement.pk, type(erreur).__name__)
        return False
    return True


def _distribuer_un(evenement):
    """(livrées, échecs) pour cet événement ; le marque distribué quand chaque abonné a réussi ou est abandonné."""
    livrees = echecs = 0
    terminees = True
    for abonne in [inscrit for inscrit in _abonnes.values() if inscrit.type_evenement == evenement.type]:
        livraison, _ = LivraisonEvenement.objects.get_or_create(evenement=evenement, abonne=abonne.nom)
        if not _livraison_terminee(livraison):
            if _livrer(abonne, evenement, livraison):
                livrees += 1
            else:
                echecs += 1
        terminees = terminees and _livraison_terminee(livraison)
    if terminees:
        EvenementMetier.objects.filter(pk=evenement.pk).update(distribue_le=timezone.now())
    return livrees, echecs


def distribuer(*, limite=100):
    """Distribue les événements non distribués, du plus ancien au plus récent, par lots de `limite`."""
    a_traiter = list(EvenementMetier.objects.filter(distribue_le__isnull=True).order_by("emis_le", "pk")[:limite])
    livrees = echecs = 0
    for evenement in a_traiter:
        livrees_un, echecs_un = _distribuer_un(evenement)
        livrees, echecs = livrees + livrees_un, echecs + echecs_un
    return ResumeDistribution(evenements=len(a_traiter), livrees=livrees, echecs=echecs)


def livraisons_en_echec():
    """Livraisons abandonnées après `MAX_TENTATIVES` : à superviser, jamais relues seules."""
    return LivraisonEvenement.objects.filter(livree_le__isnull=True, tentatives__gte=MAX_TENTATIVES).select_related("evenement")
