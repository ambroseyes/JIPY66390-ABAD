"""Suite automatique : quand une échéance reliée à une règle est marquée « faite », la SUIVANTE est créée par le moteur fail-closed.

Aucune règle légale ici (voir md_conformite.models). La suivante n'est créée que si le moteur répond avec une règle validée, complète,
sourcée, en vigueur et sans ambiguïté ; sinon rien n'est créé et le motif est expliqué. Une échéance sans règle ne crée rien : sans
règle, aucune récurrence n'est connue. Aucun texte ne dit qu'une obligation est « conforme ».

Deux temps, pour que la panne de la piste d'audit ne puisse jamais défaire un passage à « fait » :
  1. `creer_suivante`, DANS la transaction et sous le verrou de l'échéance faite (au plus une suivante, clé `precedente`) ;
  2. `annoncer_suite`, APRÈS la transaction : piste d'audit et messages.
"""
import logging
from dataclasses import dataclass
from enum import StrEnum

from django.contrib import messages
from django.db import IntegrityError, transaction

from audit.models import Action
from audit.services import record
from md_conformite.models import EcheanceConformite, RegleConformite
from md_conformite.moteur import Etat, evaluer

logger = logging.getLogger(__name__)
OBJET_TYPE = "md_conformite.echeanceconformite"


class Suite(StrEnum):
    CREEE = "creee"
    DEJA_CREEE = "deja_creee"
    SANS_REGLE = "sans_regle"
    INDETERMINEE = "indeterminee"
    CONFLIT = "conflit"


@dataclass(frozen=True)
class ResultatSuite:
    suite: Suite
    suivante: EcheanceConformite | None = None
    regle: RegleConformite | None = None
    motifs: tuple = ()


def creer_suivante(utilisateur, echeance, aujourd_hui):
    """Crée l'échéance suivante de `echeance` (qui vient d'être marquée faite). À appeler DANS la transaction, `echeance` verrouillée.

    Une panne de base se propage (la transaction entière est annulée : ni « faite » à moitié, ni doublon). Un conflit sur la contrainte
    d'unicité est rattrapé dans un point de sauvegarde : le passage à « fait » reste valable, la suite est expliquée.
    """
    if echeance.regle_id is None:
        return ResultatSuite(Suite.SANS_REGLE)
    if EcheanceConformite.objects.filter(precedente=echeance).exists():
        return ResultatSuite(Suite.DEJA_CREEE)
    liee = echeance.regle
    evaluation = evaluer(liee.code, liee.profil, echeance.date_realisation, aujourd_hui)
    if evaluation.etat != Etat.ECHEANCE_CALCULEE:
        return ResultatSuite(Suite.INDETERMINEE, motifs=evaluation.motifs)
    try:
        with transaction.atomic():  # point de sauvegarde : un conflit n'abîme pas la transaction du passage à « fait »
            suivante = EcheanceConformite(
                user=utilisateur, intitule=echeance.intitule, date_echeance=evaluation.prochaine_echeance,
                regle=evaluation.regle, point_de_depart=echeance.date_realisation, precedente=echeance)
            suivante.save()
    except IntegrityError:
        logger.exception("échéance suivante de %s non créée : conflit avec la base", echeance.pk)
        return ResultatSuite(Suite.CONFLIT)
    return ResultatSuite(Suite.CREEE, suivante=suivante, regle=evaluation.regle)


def annoncer_suite(request, resultat):
    """Piste d'audit (sans aucun texte de source) et message sobre pour la personne."""
    suite = resultat.suite
    if suite == Suite.CREEE:
        record(Action.ECHEANCE_CONFORMITE, request=request, objet_type=OBJET_TYPE, objet_id=resultat.suivante.pk,
               details={"operation": "suivante_creee", "regle": resultat.regle.code, "version": resultat.regle.version,
                        "precedente": resultat.suivante.precedente_id})
        messages.success(request, f"Échéance suivante créée pour le {resultat.suivante.date_echeance:%d/%m/%Y}.")
    elif suite == Suite.DEJA_CREEE:
        messages.info(request, "L'échéance suivante est déjà créée : aucun doublon n'est ajouté.")
    elif suite == Suite.SANS_REGLE:
        messages.info(request, "Aucune échéance suivante n'a été créée : cette échéance est sans règle appliquée, "
                               "aucune récurrence n'est connue.")
    elif suite == Suite.INDETERMINEE:
        messages.warning(request, "Aucune échéance suivante n'a été créée : " + " ".join(resultat.motifs))
    else:
        messages.error(request, "L'échéance suivante n'a pas pu être créée (une autre personne vient peut-être de la créer) : "
                                "vérifiez la liste, puis réessayez au besoin.")
