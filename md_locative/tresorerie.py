"""Trésorerie prévisionnelle des loyers (INV-04) : encaissé, attendu et arriéré SÉPARÉS, lecture seule, sans double compte.

Chaque échéance est partagée UNE seule fois : ce qui est déjà encaissé est dans le journal (`MouvementLoyer`, par date de valeur) ; ce qui reste à payer
est « attendu » si l'échéance n'est pas échue, « arriéré » si elle l'est. Pour une échéance, encaissé cumulé + reste à payer = montant dû.
Le solde réglé AVANT le journal n'est jamais compté comme encaissement (non justifiable) : il est signalé à part.

Période : elle borne les dates de valeur des mouvements (encaissé) ET les dates d'échéance (attendu, arriéré). L'hypothèse de recouvrement (0 à 100 %) ne
touche pas l'arriéré : elle ne produit que le « recouvrement supposé » de la projection, toujours affiché comme une hypothèse. Montants en euros : les
loyers portent la devise du contrat, aucune conversion n'est faite ici.
Filtre par bien : le lien bail-bien n'est stocké que par l'adresse écrite : il est signalé comme tel (`bien_par_adresse`), jamais présenté comme un fait.
"""
import copy
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from itertools import groupby

from core.autorisation import peut
from core.catalogue import DONNEES_LIRE
from core.graphe import _suggestions_par_adresse
from core.agence_active import activer
from core.models import Membre
from core.scope import perimetre_de
from md_locative.models import EcheanceLoyer, FICHE_BIEN_LOCATIVE_locat, MouvementLoyer, ReglementRefuseError

__all__ = ["MoisTresorerie", "Tresorerie", "previsionnel"]

ZERO = Decimal("0.00")
CENT = Decimal("100")
CENTIMES = Decimal("0.01")


@dataclass(frozen=True)
class MoisTresorerie:
    annee: int
    mois: int
    encaisse: Decimal
    attendu: Decimal
    arriere: Decimal


@dataclass(frozen=True)
class Tresorerie:
    debut: date
    fin: date
    aujourd_hui: date
    organisation: object
    bien: object
    bien_par_adresse: bool
    encaisse: Decimal           # net des annulations, par date de valeur
    attendu: Decimal            # reste à payer des échéances non échues
    arriere: Decimal            # reste à payer des échéances échues
    hypothese: Decimal          # pourcentage de l'arriéré supposé recouvré (0 par défaut)
    arriere_suppose: Decimal
    projection: Decimal         # encaissé + attendu + arriéré supposé
    anterieur_non_journalise: Decimal
    mois: tuple


# Un seul message pour « n'existe pas » et « existe mais n'est pas à vous » : l'identifiant d'une agence ou d'un bien d'autrui ne doit pas être sondable (SEC-04).
FILTRE_INTROUVABLE = "Ce filtre ne correspond à rien dans vos agences."


def _hypothese_valide(valeur):
    if not isinstance(valeur, Decimal) or not valeur.is_finite() or not Decimal(0) <= valeur <= CENT:
        raise ReglementRefuseError("L'hypothèse de recouvrement doit être un pourcentage entre 0 et 100.")
    return valeur


def _utilisateur_dans(user, organisation):
    """(utilisateur, agence) : `user` lui-même dans son agence active, ou une COPIE dont l'agence active est `organisation` si le compte en est membre avec
    le droit de lecture (l'objet de la requête n'est jamais modifié). Sinon : « introuvable », rien sur l'existence de l'agence."""
    if organisation is None:
        adhesion = getattr(user, "membre", None)
        return user, (adhesion.organisation if adhesion is not None else None)
    if not Membre.objects.filter(user=user, organisation=organisation).exists():
        raise ReglementRefuseError(FILTRE_INTROUVABLE)
    copie = copy.copy(user)
    activer(copie, organisation.pk)
    if not peut(copie, DONNEES_LIRE, organisation):
        raise ReglementRefuseError(FILTRE_INTROUVABLE)
    return copie, organisation


def _baux_du_bien(perimetre, agence, bien):
    if bien is None:
        return None
    if agence is None or not FICHE_BIEN_LOCATIVE_locat.objects.filter(organisation=agence, pk=bien.pk).exists():   # un bien appartient à une agence
        raise ReglementRefuseError(FILTRE_INTROUVABLE)
    baux, _ = _suggestions_par_adresse(perimetre, bien)
    return [bail.pk for bail in baux]


def _mois(encaisses, echeances, aujourd_hui):
    cles = sorted({(m.date_valeur.year, m.date_valeur.month) for m in encaisses} | {(e.date_echeance.year, e.date_echeance.month) for e in echeances})
    lignes = []
    for annee, mois in cles:
        net = sum((_signe(m) for m in encaisses if (m.date_valeur.year, m.date_valeur.month) == (annee, mois)), ZERO)
        du_mois = [e for e in echeances if (e.date_echeance.year, e.date_echeance.month) == (annee, mois)]
        attendu = sum((e.reste_a_payer for e in du_mois if e.date_echeance >= aujourd_hui), ZERO)
        arriere = sum((e.reste_a_payer for e in du_mois if e.date_echeance < aujourd_hui), ZERO)
        lignes.append(MoisTresorerie(annee, mois, net, attendu, arriere))
    return tuple(lignes)


def _signe(mouvement):
    return mouvement.montant if mouvement.sens == MouvementLoyer.REGLEMENT else -mouvement.montant


def previsionnel(user, debut: date, fin: date, aujourd_hui: date, *, bien=None, organisation=None,
                 hypothese_recouvrement: Decimal = ZERO) -> Tresorerie:
    """Trésorerie de loyers de l'agence entre `debut` et `fin` (bornes comprises) ; `ReglementRefuseError` si un filtre est invalide ou hors périmètre."""
    if debut > fin:
        raise ReglementRefuseError("La période est inversée : le début suit la fin.")
    hypothese = _hypothese_valide(hypothese_recouvrement)
    user, agence = _utilisateur_dans(user, organisation)
    perimetre = perimetre_de(user)
    baux = _baux_du_bien(perimetre, agence, bien)
    echeances_de_l_agence = EcheanceLoyer.objects.filter(perimetre.q)
    mouvements = MouvementLoyer.objects.filter(perimetre.q, date_valeur__range=(debut, fin))
    if baux is not None:
        echeances_de_l_agence = echeances_de_l_agence.filter(bail__in=baux)
        mouvements = mouvements.filter(echeance__bail__in=baux)
    echeances = list(echeances_de_l_agence.filter(date_echeance__range=(debut, fin)).order_by("date_echeance", "pk"))
    encaisses = list(mouvements.order_by("date_valeur", "pk"))
    encaisse = sum((_signe(m) for m in encaisses), ZERO)
    attendu = sum((e.reste_a_payer for e in echeances if e.date_echeance >= aujourd_hui), ZERO)
    arriere = sum((e.reste_a_payer for e in echeances if e.date_echeance < aujourd_hui), ZERO)
    journal = {cle: sum((_signe(m) for m in lignes), ZERO) for cle, lignes in groupby(
        sorted(MouvementLoyer.objects.filter(echeance__in=[e.pk for e in echeances]), key=lambda m: m.echeance_id), key=lambda m: m.echeance_id)}
    anterieur = sum((max(e.montant_regle - journal.get(e.pk, ZERO), ZERO) for e in echeances), ZERO)
    suppose = (arriere * hypothese / CENT).quantize(CENTIMES)
    return Tresorerie(debut=debut, fin=fin, aujourd_hui=aujourd_hui, organisation=agence, bien=bien, bien_par_adresse=bien is not None,
                      encaisse=encaisse, attendu=attendu, arriere=arriere, hypothese=hypothese, arriere_suppose=suppose,
                      projection=encaisse + attendu + suppose, anterieur_non_journalise=anterieur, mois=_mois(encaisses, echeances, aujourd_hui))
