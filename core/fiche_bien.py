"""Situation d'un bien à 360° (INV-01, INV-03, INV-08) : baux, solde et origine de chaque montant, pièces et échéances de conformité, prochaine action.

Tout est CALCULÉ sur les données de l'agence : le solde vient des échéances de loyer et de leur journal (chaque montant renvoie à son explication) ;
le lien bail-bien reste « suggéré » (adresse écrite, `core.graphe`). Les pièces de conformité sont les documents du bien rattachés à une échéance de
conformité : une échéance sans pièce n'a aucun lien au bien dans les données, elle n'est donc pas attribuée (aucune attribution inventée).
La prochaine action n'est proposée que si le rôle l'autorise ; sans élément en attente, il n'y en a aucune.
"""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from django.urls import reverse

from core.autorisation import peut
from core.catalogue import DONNEES_ECRIRE
from core.graphe import _suggestions_par_adresse, bien_visible
from core.scope import perimetre_de
from md_conformite.models import EcheanceConformite
from md_GED.models import FICHE_DOCUMENT
from md_locative.models import EcheanceLoyer

ZERO = Decimal("0.00")


@dataclass(frozen=True)
class LigneEcheance:
    echeance: EcheanceLoyer
    reste: Decimal
    statut: str
    url_explication: str


@dataclass(frozen=True)
class SituationBail:
    bail: object
    statut: str
    relation_suggeree: bool
    echeances: tuple            # échéances non soldées seulement


@dataclass(frozen=True)
class Piece:
    nom: str
    document_id: int
    intitule_conformite: str


@dataclass(frozen=True)
class LigneConformite:
    echeance: EcheanceConformite
    statut: str
    nombre_pieces: int


@dataclass(frozen=True)
class ProchaineAction:
    libelle: str
    url: str
    raison: str


@dataclass(frozen=True)
class SituationBien:
    bien: object
    baux: tuple
    du: Decimal
    regle: Decimal
    reste: Decimal
    arriere: Decimal
    pieces: tuple
    conformite: tuple
    prochaine_action: object


def _prochaine_action(user, baux, conformite):
    ouvertes = sorted((ligne for situation in baux for ligne in situation.echeances if ligne.statut == EcheanceLoyer.STATUT_EN_RETARD),
                      key=lambda ligne: (ligne.echeance.date_echeance, ligne.echeance.pk))
    if ouvertes:
        ancienne = ouvertes[0]
        raison = f"Loyer n°{ancienne.echeance.numero} du {ancienne.echeance.date_echeance:%d/%m/%Y} en retard : reste {ancienne.reste} €."
        if peut(user, DONNEES_ECRIRE):
            return ProchaineAction("Préparer la relance", reverse("liste_relances"), raison)
        return ProchaineAction("Voir pourquoi ce solde", ancienne.url_explication, raison)
    retards = [ligne for ligne in conformite if ligne.statut == EcheanceConformite.EN_RETARD]
    if retards:
        premiere = retards[0]
        return ProchaineAction("Ouvrir l'échéance de conformité", reverse("detail_echeance_conformite", args=[premiere.echeance.pk]),
                               f"« {premiere.echeance.intitule} » devait être faite le {premiere.echeance.date_echeance:%d/%m/%Y}.")
    return None


def situation_du_bien(user, bien, aujourd_hui: date):
    """La situation du bien pour l'agence de `user`, ou `None` si ce bien n'existe pas pour elle."""
    if not bien_visible(user, bien):
        return None
    perimetre = perimetre_de(user)
    baux_lies, _ = _suggestions_par_adresse(perimetre, bien)
    echeances = list(EcheanceLoyer.objects.filter(perimetre.q, bail__in=[bail.pk for bail in baux_lies]).order_by("date_echeance", "pk"))
    situations = []
    for bail in baux_lies:
        ouvertes = tuple(LigneEcheance(e, e.reste_a_payer, e.statut(aujourd_hui), reverse("solde_loyer", args=[e.pk]))
                         for e in echeances if e.bail_id == bail.pk and e.reste_a_payer > 0)
        situations.append(SituationBail(bail, bail.statut(aujourd_hui), True, ouvertes))
    documents = list(FICHE_DOCUMENT.objects.filter(perimetre.q, bien=bien, echeance_conformite__isnull=False)
                     .select_related("echeance_conformite").order_by("name", "pk"))
    pieces = tuple(Piece(d.name, d.pk, d.echeance_conformite.intitule) for d in documents)
    par_echeance = {}
    for document in documents:
        par_echeance.setdefault(document.echeance_conformite_id, [document.echeance_conformite, 0])[1] += 1
    conformite = tuple(LigneConformite(echeance, echeance.statut_affiche(aujourd_hui), nombre)
                       for echeance, nombre in sorted(par_echeance.values(), key=lambda item: (item[0].date_echeance, item[0].pk)))
    baux = tuple(situations)
    return SituationBien(
        bien=bien, baux=baux, du=sum((e.montant for e in echeances), ZERO), regle=sum((e.montant_regle for e in echeances), ZERO),
        reste=sum((e.reste_a_payer for e in echeances), ZERO),
        arriere=sum((e.reste_a_payer for e in echeances if e.date_echeance < aujourd_hui), ZERO), pieces=pieces, conformite=conformite,
        prochaine_action=_prochaine_action(user, baux, conformite))
