"""Moteur de tâches : proposer, faire valider, exécuter, réessayer, escalader, annuler, reprendre, vérifier la clôture (ADR-0014).

Chaque changement d'état est une transition de `MACHINE_TACHE` (`core.machine`) : permission, garde, état relu sous verrou et événement dans la
même transaction. Le journal d'une tâche est la suite de ses événements (`correlation`). Les acteurs automatiques n'ont pas d'utilisateur :
seules les transitions sans permission (démarrer, terminer, réessayer, échouer, récupérer, escalader, valider automatiquement) leur sont ouvertes,
et `valider_auto` exige un niveau automatique ET un risque faible.

Ce n'est pas un planificateur : rien ne s'exécute seul. `executer_taches`, `escalader_en_retard` et `recuperer_bloquees` doivent être lancées à
intervalle régulier (commande `executer_taches`). Aucune notification n'est envoyée : l'escalade et l'échec sont des événements auxquels un
abonné peut réagir.
"""
import logging
from dataclasses import dataclass
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone

from core.autonomie import Niveau, action_de, niveau_effectif
from core.catalogue import DONNEES_ECRIRE, TACHES_VALIDER, TACHES_VALIDER_SENSIBLE
from core.evenements import publier
from core.machine import MachineAEtats, Transition, TransitionRefusee, effectuer_transition
from core.models import Tache
from core.services import organisation_de

logger = logging.getLogger(__name__)

ATTENTE_INITIALE = timedelta(minutes=1)
ATTENTE_MAXIMALE = timedelta(hours=1)
DELAI_RECUPERATION = timedelta(minutes=15)
PRIORITE_URGENTE, PRIORITE_BASSE = 1, 4
LONGUEUR_ERREUR = 100


class VerificationEchouee(Exception):  # noqa: N818 - nom du domaine ; sa classe est l'erreur conservée sur la tâche
    """La clôture n'est pas acquise : l'action a tourné mais son résultat ne se vérifie pas."""


@dataclass(frozen=True)
class ResumeExecution:
    executees: int
    reussies: int
    reessais: int
    echecs: int


def _attente(tentatives):
    return min(ATTENTE_INITIALE * 2 ** max(tentatives - 1, 0), ATTENTE_MAXIMALE)


def _verification(tache):
    action = action_de(tache.code_action)
    return action.verifier(tache) if action.verifier else None


# --- gardes
def _garde_validation(tache, user, contexte):
    if tache.niveau == Niveau.ASSISTE:
        return "Une suggestion ne se valide pas : on la traite puis on l'acquitte."
    return None


def _garde_faible_risque(tache, user, contexte):
    return _garde_validation(tache, user, contexte) or ("Cette action est sensible : seul le gérant peut la valider." if tache.risque_eleve else None)


def _garde_validation_automatique(tache, user, contexte):
    if tache.niveau != Niveau.AUTOMATIQUE or tache.risque_eleve:
        return "Seule une action automatique à faible risque se valide sans personne."
    return None


def _garde_reprise_faible_risque(tache, user, contexte):
    return "Cette action est sensible : seul le gérant peut la reprendre." if tache.risque_eleve else None


def _garde_acquittement(tache, user, contexte):
    if tache.niveau != Niveau.ASSISTE:
        return "Seule une suggestion s'acquitte à la main : cette action est exécutée par le système."
    return _verification(tache)


def _garde_demarrage(tache, user, contexte):
    if tache.niveau == Niveau.ASSISTE:
        return "Le système n'exécute jamais une suggestion."
    return None if contexte["maintenant"] >= tache.execution_prevue_le else "Pas encore l'heure prévue."


def _garde_escalade(tache, user, contexte):
    return None if contexte["maintenant"] > tache.echeance_validation else "Le délai de validation n'est pas dépassé."


def _garde_reessai(tache, user, contexte):
    return None if tache.tentatives < tache.max_tentatives else "Plus de tentative disponible."


def _garde_echec(tache, user, contexte):
    return None if tache.tentatives >= tache.max_tentatives else "Il reste des tentatives."


def _garde_recuperation(tache, user, contexte):
    if tache.demarree_le is None or contexte["maintenant"] - tache.demarree_le < contexte["delai"]:
        return "La tâche n'est pas restée bloquée assez longtemps."
    return None


# --- effets (renvoient les champs modifiés)
def _poser_validation(tache, contexte):
    tache.validee_par, tache.validee_le = contexte.get("utilisateur"), contexte["maintenant"]
    return ("validee_par", "validee_le")


def _demarrer(tache, contexte):
    tache.tentatives, tache.demarree_le = tache.tentatives + 1, contexte["maintenant"]
    return ("tentatives", "demarree_le")


def _cloturer(tache, contexte):
    tache.terminee_le, tache.demarree_le = contexte["maintenant"], None
    return ("terminee_le", "demarree_le")


def _planifier_reessai(tache, contexte):
    tache.execution_prevue_le = contexte["maintenant"] + _attente(tache.tentatives)
    tache.derniere_erreur, tache.demarree_le = contexte["erreur"], None
    return ("execution_prevue_le", "derniere_erreur", "demarree_le")


def _noter_echec(tache, contexte):
    tache.derniere_erreur, tache.demarree_le = contexte["erreur"], None
    return ("derniere_erreur", "demarree_le")


def _remettre_en_file(tache, contexte):
    tache.execution_prevue_le, tache.derniere_erreur, tache.demarree_le = contexte["maintenant"], "Interrompue", None
    return ("execution_prevue_le", "derniere_erreur", "demarree_le")


def _repartir_a_zero(tache, contexte):
    tache.tentatives, tache.derniere_erreur, tache.execution_prevue_le = 0, "", contexte["maintenant"]
    return ("tentatives", "derniere_erreur", "execution_prevue_le")


def _relancer_la_decision(tache, contexte):
    tache.echeance_validation = contexte["maintenant"] + action_de(tache.code_action).delai_validation
    tache.validee_par, tache.validee_le = None, None
    return ("echeance_validation", "validee_par", "validee_le")


def _monter_la_priorite(tache, contexte):
    tache.priorite = max(PRIORITE_URGENTE, tache.priorite - 1)
    return ("priorite",)


A_DECIDER = ("proposee", "escaladee")

MACHINE_TACHE = MachineAEtats(
    nom="tache",
    etats=Tache.STATUTS,
    initial="proposee",
    transitions=(
        Transition("valider", A_DECIDER, "validee", "tache.validee.v1", permission=TACHES_VALIDER,
                   garde=_garde_faible_risque, effet=_poser_validation),
        Transition("valider_sensible", A_DECIDER, "validee", "tache.validee.v1", permission=TACHES_VALIDER_SENSIBLE,
                   garde=_garde_validation, effet=_poser_validation),
        Transition("valider_auto", ("proposee",), "validee", "tache.validee.v1", garde=_garde_validation_automatique,
                   effet=_poser_validation),
        Transition("refuser", A_DECIDER, "refusee", "tache.refusee.v1", permission=TACHES_VALIDER),
        Transition("acquitter", A_DECIDER, "terminee", "tache.acquittee.v1", permission=DONNEES_ECRIRE,
                   garde=_garde_acquittement, effet=_cloturer),
        Transition("escalader", ("proposee",), "escaladee", "tache.escaladee.v1", garde=_garde_escalade, effet=_monter_la_priorite),
        Transition("demarrer", ("validee",), "en_cours", "tache.demarree.v1", garde=_garde_demarrage, effet=_demarrer),
        Transition("terminer", ("en_cours",), "terminee", "tache.terminee.v1", effet=_cloturer),
        Transition("reessayer", ("en_cours",), "validee", "tache.reessai_planifie.v1", garde=_garde_reessai, effet=_planifier_reessai),
        Transition("echouer", ("en_cours",), "echouee", "tache.echouee.v1", garde=_garde_echec, effet=_noter_echec),
        Transition("recuperer", ("en_cours",), "validee", "tache.recuperee.v1", garde=_garde_recuperation, effet=_remettre_en_file),
        Transition("reprendre", ("echouee",), "validee", "tache.reprise.v1", permission=TACHES_VALIDER,
                   garde=_garde_reprise_faible_risque, effet=_repartir_a_zero),
        Transition("reprendre_sensible", ("echouee",), "validee", "tache.reprise.v1", permission=TACHES_VALIDER_SENSIBLE,
                   effet=_repartir_a_zero),
        Transition("annuler", ("proposee", "escaladee", "validee", "echouee"), "annulee", "tache.annulee.v1", permission=TACHES_VALIDER),
        Transition("rouvrir", ("annulee", "refusee"), "proposee", "tache.rouverte.v1", permission=TACHES_VALIDER,
                   effet=_relancer_la_decision),
    ),
)


def _transitionner(tache, nom, *, user=None, maintenant, **contexte):
    resultat, _ = effectuer_transition(MACHINE_TACHE, tache, "statut", nom, user=user, organisation=tache.organisation,
                                       contexte={"maintenant": maintenant, "utilisateur": user, **contexte}, correlation=tache.correlation)
    tache.refresh_from_db()
    return resultat


def _maintenant(maintenant):
    return maintenant or timezone.now()


# --- proposition
def taches_de_l_agence(user):
    organisation = organisation_de(user)
    return Tache.objects.filter(organisation=organisation) if organisation else Tache.objects.none()


def proposer(code, organisation, objet, *, titre, cle, priorite=3, charge=None, delai=timedelta(0), evenement=None, correlation=None,
             maintenant=None):
    """Crée la tâche (état « proposée ») et publie `tache.proposee.v1` ; renvoie (tâche, créée). Idempotent par (agence, clé).

    Une action automatique à faible risque est validée aussitôt par le système, sans personne. Tout le reste attend une décision humaine.
    """
    action = action_de(code)
    if isinstance(priorite, bool) or not isinstance(priorite, int) or not PRIORITE_URGENTE <= priorite <= PRIORITE_BASSE:
        raise ValueError(f"La priorité doit être un entier de {PRIORITE_URGENTE} (urgente) à {PRIORITE_BASSE} (basse).")
    maintenant = _maintenant(maintenant)
    existante = Tache.objects.filter(organisation=organisation, cle=cle).first()
    if existante:
        return existante, False
    niveau = niveau_effectif(organisation, action)
    lie = correlation or (evenement.correlation if evenement else None)
    try:
        with transaction.atomic():
            tache = Tache.objects.create(
                organisation=organisation, code_action=code, titre=titre, objet_type=objet._meta.label_lower, objet_id=str(objet.pk),
                charge=charge or {}, cle=cle, niveau=niveau.value, risque_eleve=action.risque.eleve, priorite=priorite,
                max_tentatives=action.max_tentatives, cree_le=maintenant, echeance_validation=maintenant + action.delai_validation,
                execution_prevue_le=maintenant + delai, evenement_source=evenement.pk if evenement else None,
                **({"correlation": lie} if lie else {}))
            publier("tache.proposee.v1", organisation=organisation, objet=tache, correlation=tache.correlation,
                    charge={"action": code, "niveau": niveau.value, "priorite": priorite, "risque_eleve": action.risque.eleve})
    except IntegrityError:
        return Tache.objects.get(organisation=organisation, cle=cle), False  # une autre exécution l'a créée entre-temps
    if niveau == Niveau.AUTOMATIQUE and not action.risque.eleve:
        _transitionner(tache, "valider_auto", maintenant=maintenant)
    return tache, True


# --- décisions humaines
def valider(user, tache, *, maintenant=None):
    nom = "valider_sensible" if tache.risque_eleve else "valider"
    return _transitionner(tache, nom, user=user, maintenant=_maintenant(maintenant))


def refuser(user, tache, *, maintenant=None):
    return _transitionner(tache, "refuser", user=user, maintenant=_maintenant(maintenant))


def acquitter(user, tache, *, maintenant=None):
    """Une personne dit avoir fait une suggestion ; la clôture est vérifiée sur la fiche réelle avant d'être acceptée."""
    return _transitionner(tache, "acquitter", user=user, maintenant=_maintenant(maintenant))


def annuler(user, tache, *, maintenant=None):
    return _transitionner(tache, "annuler", user=user, maintenant=_maintenant(maintenant))


def rouvrir(user, tache, *, maintenant=None):
    return _transitionner(tache, "rouvrir", user=user, maintenant=_maintenant(maintenant))


def reprendre(user, tache, *, maintenant=None):
    nom = "reprendre_sensible" if tache.risque_eleve else "reprendre"
    return _transitionner(tache, nom, user=user, maintenant=_maintenant(maintenant))


# --- exécution par le système
def _signaler_echec(tache, nom_erreur, maintenant):
    nom = "reessayer" if tache.tentatives < tache.max_tentatives else "echouer"
    _transitionner(tache, nom, maintenant=maintenant, erreur=nom_erreur[:LONGUEUR_ERREUR])
    return nom


def _executer_une(pk, maintenant):
    """'reussie', 'reessai', 'echec' ou None si une autre exécution a déjà pris la tâche."""
    tache = Tache.objects.get(pk=pk)
    try:
        _transitionner(tache, "demarrer", maintenant=maintenant)
    except TransitionRefusee:
        return None
    try:
        with transaction.atomic():
            action = action_de(tache.code_action)
            action.handler(tache)
            if _verification(tache):
                raise VerificationEchouee
    except Exception as erreur:  # noqa: BLE001 - une action défaillante ne doit bloquer ni les autres tâches ni le moteur ; sa classe est notée
        logger.warning("tâche %s (%s) en échec : %s", tache.pk, tache.code_action, type(erreur).__name__)
        return "reessai" if _signaler_echec(tache, type(erreur).__name__, maintenant) == "reessayer" else "echec"
    _transitionner(tache, "terminer", maintenant=maintenant)
    return "reussie"


def executer_taches(maintenant=None, limite=50):
    """Exécute les tâches validées et dues, les plus urgentes d'abord. Une suggestion n'est jamais exécutée."""
    maintenant = _maintenant(maintenant)
    dues = (Tache.objects.filter(statut="validee", execution_prevue_le__lte=maintenant).exclude(niveau=Niveau.ASSISTE.value)
            .order_by("priorite", "execution_prevue_le", "pk").values_list("pk", flat=True)[:limite])
    issues = [_executer_une(pk, maintenant) for pk in list(dues)]
    return ResumeExecution(executees=sum(issue is not None for issue in issues), reussies=issues.count("reussie"),
                           reessais=issues.count("reessai"), echecs=issues.count("echec"))


def escalader_en_retard(maintenant=None):
    """Escalade les tâches que personne n'a décidées à temps (priorité relevée, événement publié). Renvoie leur nombre."""
    maintenant = _maintenant(maintenant)
    nombre = 0
    for tache in Tache.objects.filter(statut="proposee", echeance_validation__lt=maintenant):
        try:
            _transitionner(tache, "escalader", maintenant=maintenant)
            nombre += 1
        except TransitionRefusee:
            continue
    return nombre


def recuperer_bloquees(maintenant=None, delai=DELAI_RECUPERATION):
    """Remet en file une tâche restée « en cours » après l'arrêt du processus ; la tentative perdue compte. Renvoie leur nombre."""
    maintenant = _maintenant(maintenant)
    nombre = 0
    for tache in Tache.objects.filter(statut="en_cours", demarree_le__lte=maintenant - delai):
        nom = "recuperer" if tache.tentatives < tache.max_tentatives else "echouer"
        try:
            _transitionner(tache, nom, maintenant=maintenant, delai=delai, erreur="Interrompue")
            nombre += 1
        except TransitionRefusee:
            continue
    return nombre
