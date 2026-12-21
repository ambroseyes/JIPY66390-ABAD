"""Cycle de vie explicite d'un bail (INV-06), en machine à états (ADR-0014).

Le statut calculé par les dates (`FICHE_CONTRAT_BAIL_locat.statut`) est conservé : il dit où en est le bail dans le temps. L'étape du cycle de vie
(`etat_cycle`) dit où en est la GESTION du bail, et ne change que par une transition explicite :

    en_vigueur --avenant--> en_vigueur        (loyer, charges ou date de fin modifiés)
    en_vigueur --renouvellement--> en_vigueur (nouvelle date de fin)
    en_vigueur --sortie--> sorti
    sorti --restitution_depot--> depot_restitue
    depot_restitue --archivage--> archive     (ou sorti --archivage--> archive si aucun dépôt n'a été versé)

Chaque transition écrit une ligne IMMUABLE de `HistoriqueBail` (valeurs avant et après) dans la transaction de la machine, qui publie aussi l'événement.
Aucune règle légale n'est inventée ici : pas de préavis, de durée minimale, de plafond de révision ni de délai de restitution. La restitution du dépôt
n'enregistre que la décision (restitué, retenu, motif) ; elle ne génère aucun virement ni écriture. Un avenant ne réécrit pas l'échéancier existant.
"""
import datetime
from dataclasses import dataclass
from decimal import Decimal

from django.db import IntegrityError

from core.catalogue import DONNEES_ECRIRE, TACHES_VALIDER_SENSIBLE
from core.machine import MachineAEtats, Transition, effectuer_transition
from core.scope import fiches_de_l_agence
from md_locative.models import FICHE_CONTRAT_BAIL_locat as Bail
from md_locative.models import HistoriqueBail

AVENANT, RENOUVELLEMENT, SORTIE, RESTITUTION_DEPOT, ARCHIVAGE = "avenant", "renouvellement", "sortie", "restitution_depot", "archivage"
MONTANT_MAXIMUM = Decimal("5000000")
LONGUEUR_MOTIF = 300
LIBELLES = {AVENANT: "Enregistrer un avenant", RENOUVELLEMENT: "Renouveler le bail", SORTIE: "Enregistrer la sortie du locataire",
            RESTITUTION_DEPOT: "Restituer le dépôt de garantie", ARCHIVAGE: "Archiver le bail"}


class BailIntrouvable(Exception):
    """Aucun bail de l'agence de l'utilisateur ne porte cet identifiant (un bail d'une autre agence est « introuvable », jamais « refusé »)."""


@dataclass(frozen=True)
class ResultatCycle:
    bail: object
    historique: object
    rejoue: bool


def _date(valeur):
    return isinstance(valeur, datetime.date) and not isinstance(valeur, datetime.datetime)


def _montant(valeur):
    return isinstance(valeur, Decimal) and valeur.is_finite() and Decimal("0") <= valeur <= MONTANT_MAXIMUM


def _instantane(bail):
    return {"loyer_mensuel": f"{bail.loyer_mensuel:.2f}", "charges_mensuelles": f"{bail.charges_mensuelles:.2f}",
            "depot_garantie": f"{bail.depot_garantie:.2f}", "date_debut": bail.date_debut.isoformat() if bail.date_debut else "",
            "date_fin": bail.date_fin.isoformat() if bail.date_fin else "", "date_sortie": bail.date_sortie.isoformat() if bail.date_sortie else ""}


# -- gardes : un motif de refus ou None ---------------------------------------------------------------------------------------------------------
def _motif_et_date(contexte):
    if not _date(contexte.get("date_effet")):
        return "La date d'effet est obligatoire."
    if not str(contexte.get("motif") or "").strip():
        return "Le motif est obligatoire."
    if len(str(contexte["motif"])) > LONGUEUR_MOTIF:
        return f"Le motif ne peut pas dépasser {LONGUEUR_MOTIF} caractères."
    return None


def _fin_coherente(bail, fin):
    return None if bail.date_debut is None or fin >= bail.date_debut else "La date de fin ne peut pas précéder la date de début."


def _garde_avenant(bail, _user, contexte):
    refus = _motif_et_date(contexte)
    if refus:
        return refus
    nouveau = {champ: contexte.get(champ) for champ in ("loyer_mensuel", "charges_mensuelles", "date_fin") if contexte.get(champ) is not None}
    for champ in ("loyer_mensuel", "charges_mensuelles"):
        if champ in nouveau and not _montant(nouveau[champ]):
            return "Un montant doit être un nombre décimal positif ou nul, dans la limite autorisée."
    if "date_fin" in nouveau:
        if not _date(nouveau["date_fin"]):
            return "La date de fin n'est pas valide."
        if _fin_coherente(bail, nouveau["date_fin"]):
            return _fin_coherente(bail, nouveau["date_fin"])
    if all(getattr(bail, champ) == valeur for champ, valeur in nouveau.items()):
        return "Un avenant doit modifier au moins le loyer, les charges ou la date de fin."
    return None


def _garde_renouvellement(bail, _user, contexte):
    refus = _motif_et_date(contexte)
    if refus:
        return refus
    if bail.date_fin is None:
        return "Un bail de durée indéterminée ne se renouvelle pas : il n'a pas de date de fin."
    fin = contexte.get("date_fin")
    if not _date(fin):
        return "La nouvelle date de fin est obligatoire."
    if fin <= bail.date_fin:
        return "La nouvelle date de fin doit être postérieure à la date de fin actuelle."
    loyer = contexte.get("loyer_mensuel")
    if loyer is not None and not _montant(loyer):
        return "Le nouveau loyer doit être un nombre décimal positif ou nul, dans la limite autorisée."
    return None


def _garde_sortie(bail, _user, contexte):
    refus = _motif_et_date(contexte)
    if refus:
        return refus
    if bail.date_debut is not None and contexte["date_effet"] < bail.date_debut:
        return "La sortie ne peut pas précéder le début du bail."
    return None


def _garde_restitution(bail, _user, contexte):
    if not _date(contexte.get("date_effet")):
        return "La date de restitution est obligatoire."
    restitue = contexte.get("montant_restitue")
    if not _montant(restitue):
        return "Le montant restitué est obligatoire (0 si rien n'est restitué)."
    if restitue > bail.depot_garantie:
        return "Le montant restitué ne peut pas dépasser le dépôt de garantie versé."
    if restitue < bail.depot_garantie and not str(contexte.get("motif") or "").strip():
        return "Un motif est obligatoire quand une partie du dépôt est retenue."
    if len(str(contexte.get("motif") or "")) > LONGUEUR_MOTIF:
        return f"Le motif ne peut pas dépasser {LONGUEUR_MOTIF} caractères."
    return None


def _garde_archivage(bail, _user, contexte):
    if not _date(contexte.get("date_effet")):
        return "La date d'archivage est obligatoire."
    if bail.etat_cycle == Bail.ETAT_SORTI and bail.depot_garantie > 0:
        return "Le dépôt de garantie doit d'abord être restitué (ou la retenue enregistrée) avant d'archiver."
    return None


# -- effets : modifient le bail verrouillé, écrivent l'historique immuable ----------------------------------------------------------------------
def _historiser(nom, cible, bail, contexte, avant, **supplements):
    HistoriqueBail.objects.create(
        bail=bail, organisation=bail.organisation, transition=nom, etat_avant=bail.etat_cycle, etat_apres=cible, date_effet=contexte["date_effet"],
        motif=str(contexte.get("motif") or "").strip(), avant=avant, apres=_instantane(bail), acteur=contexte["acteur"],
        cle_idempotence=contexte.get("cle") or "", **supplements)


def _effet_avenant(bail, contexte):
    avant = _instantane(bail)
    champs = []
    for champ in ("loyer_mensuel", "charges_mensuelles", "date_fin"):
        if contexte.get(champ) is not None:
            setattr(bail, champ, contexte[champ])
            champs.append(champ)
    _historiser(AVENANT, Bail.ETAT_EN_VIGUEUR, bail, contexte, avant)
    return champs


def _effet_renouvellement(bail, contexte):
    avant = _instantane(bail)
    bail.date_fin = contexte["date_fin"]
    champs = ["date_fin"]
    if contexte.get("loyer_mensuel") is not None:
        bail.loyer_mensuel = contexte["loyer_mensuel"]
        champs.append("loyer_mensuel")
    _historiser(RENOUVELLEMENT, Bail.ETAT_EN_VIGUEUR, bail, contexte, avant)
    return champs


def _revoquer_acces_externes(bail):
    """Dans la transaction de la transition (l'état du bail n'y est pas encore écrit : `revoquer_pour_bail` exclut ce bail du calcul)."""
    from md_locative import portail
    portail.revoquer_pour_bail(bail)


def _effet_sortie(bail, contexte):
    avant = _instantane(bail)
    bail.date_sortie = contexte["date_effet"]
    champs = ["date_sortie"]
    if bail.date_fin is None or bail.date_fin > bail.date_sortie:
        bail.date_fin = bail.date_sortie
        champs.append("date_fin")
    _historiser(SORTIE, Bail.ETAT_SORTI, bail, contexte, avant)
    _revoquer_acces_externes(bail)
    return champs


def _effet_restitution(bail, contexte):
    avant = _instantane(bail)
    restitue = contexte["montant_restitue"]
    _historiser(RESTITUTION_DEPOT, Bail.ETAT_DEPOT_RESTITUE, bail, contexte, avant, montant_restitue=restitue,
                montant_retenu=bail.depot_garantie - restitue)
    return []


def _effet_archivage(bail, contexte):
    avant = _instantane(bail)
    _historiser(ARCHIVAGE, Bail.ETAT_ARCHIVE, bail, contexte, avant)
    _revoquer_acces_externes(bail)
    return []


MACHINE_BAIL = MachineAEtats(
    nom="bail",
    etats=(Bail.ETAT_EN_VIGUEUR, Bail.ETAT_SORTI, Bail.ETAT_DEPOT_RESTITUE, Bail.ETAT_ARCHIVE),
    initial=Bail.ETAT_EN_VIGUEUR,
    transitions=(
        Transition(AVENANT, (Bail.ETAT_EN_VIGUEUR,), Bail.ETAT_EN_VIGUEUR, "bail.avenant_enregistre.v1",
                   permission=DONNEES_ECRIRE, garde=_garde_avenant, effet=_effet_avenant),
        Transition(RENOUVELLEMENT, (Bail.ETAT_EN_VIGUEUR,), Bail.ETAT_EN_VIGUEUR, "bail.renouvele.v1",
                   permission=DONNEES_ECRIRE, garde=_garde_renouvellement, effet=_effet_renouvellement),
        Transition(SORTIE, (Bail.ETAT_EN_VIGUEUR,), Bail.ETAT_SORTI, "bail.sortie_enregistree.v1",
                   permission=DONNEES_ECRIRE, garde=_garde_sortie, effet=_effet_sortie),
        # Décision financière : réservée à qui valide les actions sensibles (le gérant), comme les autres décisions irréversibles.
        Transition(RESTITUTION_DEPOT, (Bail.ETAT_SORTI,), Bail.ETAT_DEPOT_RESTITUE, "bail.depot_restitue.v1",
                   permission=TACHES_VALIDER_SENSIBLE, garde=_garde_restitution, effet=_effet_restitution),
        Transition(ARCHIVAGE, (Bail.ETAT_DEPOT_RESTITUE, Bail.ETAT_SORTI), Bail.ETAT_ARCHIVE, "bail.archive.v1",
                   permission=DONNEES_ECRIRE, garde=_garde_archivage, effet=_effet_archivage),
    ),
)


def operations_possibles(bail):
    """Noms des transitions ouvertes depuis l'étape actuelle (l'autorisation reste vérifiée à l'exécution)."""
    return tuple(transition.nom for transition in MACHINE_BAIL.possibles(bail.etat_cycle))


def modifiable_a_la_main(bail):
    """Seul un bail en vigueur se modifie par son formulaire ; ensuite, seules les transitions de la machine changent le bail."""
    return bail.etat_cycle == Bail.ETAT_EN_VIGUEUR


def effectuer(user, bail_pk, nom, *, cle="", **donnees) -> ResultatCycle:
    """Applique une transition du cycle de vie. Rejouable : la même `cle` sur le même bail renvoie la ligne déjà écrite (`rejoue=True`).

    Lève `BailIntrouvable` (bail d'une autre agence compris) ou une `TransitionRefusee` (étape, droit, règle) ; dans ce cas rien n'est écrit.
    """
    bail = fiches_de_l_agence(Bail.objects.all(), user).filter(pk=bail_pk).first()
    if bail is None:
        raise BailIntrouvable(bail_pk)
    MACHINE_BAIL.par_nom(nom)
    cle = str(cle or "")[:100]
    if cle:
        existant = HistoriqueBail.objects.filter(bail=bail, cle_idempotence=cle).first()
        if existant is not None:
            return ResultatCycle(bail, existant, True)
    contexte = {**donnees, "acteur": user, "cle": cle}
    try:
        effectuer_transition(MACHINE_BAIL, bail, "etat_cycle", nom, user=user, organisation=bail.organisation, contexte=contexte,
                             charge={"bail": bail.pk, "date_effet": str(donnees.get("date_effet", ""))})
    except IntegrityError:        # deux envois simultanés de la même clé : la contrainte de la base garde le premier
        existant = HistoriqueBail.objects.filter(bail=bail, cle_idempotence=cle).first() if cle else None
        if existant is None:
            raise
        return ResultatCycle(bail, existant, True)
    bail.refresh_from_db()
    ligne = HistoriqueBail.objects.filter(bail=bail, transition=nom).order_by("-pk").first()
    return ResultatCycle(bail, ligne, False)

