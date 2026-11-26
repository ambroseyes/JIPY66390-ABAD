"""Moteur de règles de conformité : fail-closed, il n'affirme jamais qu'une obligation est remplie.

Il calcule seulement, quand une règle validée, complète, sourcée, en vigueur et sans ambiguïté existe, la prochaine date d'échéance
à partir de la dernière réalisation connue. Dans tous les autres cas il répond « indéterminé » et dit pourquoi. Il n'existe pas
d'état « conforme » : un résultat porte la règle utilisée (source, version, date de validation) pour être tracé, rien de plus.

Aucune règle légale n'est livrée avec ce code (voir md_conformite.models).
"""
import calendar
import datetime
from dataclasses import dataclass
from enum import StrEnum

from django.conf import settings

from md_conformite.models import RegleConformite


class Etat(StrEnum):
    ECHEANCE_CALCULEE = "echeance_calculee"
    INDETERMINE = "indetermine"


@dataclass(frozen=True)
class Evaluation:
    etat: Etat
    prochaine_echeance: datetime.date | None
    regle: RegleConformite | None
    motifs: tuple


def _indetermine(*motifs):
    return Evaluation(Etat.INDETERMINE, None, None, tuple(motifs))


def ajouter_mois(date, mois):
    """Ajoute des mois en ramenant le jour à la fin du mois si besoin (31 janvier + 1 mois = 28 ou 29 février)."""
    index = date.year * 12 + (date.month - 1) + mois
    annee, mois_cible = divmod(index, 12)
    mois_cible += 1
    return date.replace(year=annee, month=mois_cible, day=min(date.day, calendar.monthrange(annee, mois_cible)[1]))


def evaluer(code, profil, point_de_depart, aujourd_hui, *, accepter_fictives=None):
    """Prochaine échéance de la règle `code` pour ce profil, ou « indéterminé » avec les motifs ; jamais « conforme »."""
    if accepter_fictives is None:
        accepter_fictives = settings.CONFORMITE_ACCEPTE_REGLES_FICTIVES
    candidates = list(RegleConformite.objects.filter(code=code, profil=profil))
    if not candidates:
        return _indetermine("Aucune règle pour ce code et ce profil.")
    if not accepter_fictives:
        candidates = [r for r in candidates if not r.fictive]
        if not candidates:
            return _indetermine("Les règles de ce code sont fictives (jeu de test) : elles sont refusées hors des tests.")
    validees = [r for r in candidates if r.statut == RegleConformite.VALIDEE]
    if not validees:
        return _indetermine("Aucune version validée pour ce code et ce profil.")
    en_vigueur = [r for r in validees if r.valide_du is not None and r.valide_du <= aujourd_hui
                  and (r.valide_au is None or aujourd_hui <= r.valide_au)]
    if not en_vigueur:
        return _indetermine("Aucune version validée n'est en vigueur à cette date.")
    if len(en_vigueur) > 1:
        return _indetermine("Plusieurs versions validées se chevauchent à cette date : ambiguïté, rien n'est affirmé.")
    regle = en_vigueur[0]
    manques = regle.manques()
    if manques:  # défense en profondeur : la base et le modèle l'interdisent déjà, mais une écriture directe les contourne
        return _indetermine("Règle incomplète (il manque " + ", ".join(manques) + ") : refusée.")
    if point_de_depart is None:
        return _indetermine("Le point de départ (dernière réalisation) est inconnu : il n'est jamais deviné.")
    if point_de_depart > aujourd_hui:
        return _indetermine("Le point de départ est dans le futur : refusé.")
    return Evaluation(Etat.ECHEANCE_CALCULEE, ajouter_mois(point_de_depart, regle.periodicite_mois), regle, ())


def regles_proposables(accepter_fictives=None):
    """Une règle par couple (code, profil) : la dernière version VALIDÉE, hors règles fictives sauf dans les tests.

    C'est ce que l'application propose de relier à une échéance ; c'est ensuite `evaluer` qui décide si la règle s'applique
    réellement à la date du jour. Matrice vide : liste vide, rien n'est proposé.
    """
    if accepter_fictives is None:
        accepter_fictives = settings.CONFORMITE_ACCEPTE_REGLES_FICTIVES
    validees = RegleConformite.objects.filter(statut=RegleConformite.VALIDEE)
    if not accepter_fictives:
        validees = validees.filter(fictive=False)
    derniere = {}
    for regle in validees.order_by("version"):
        derniere[(regle.code, regle.profil)] = regle
    return sorted(derniere.values(), key=lambda r: (r.intitule, r.code, r.profil))
