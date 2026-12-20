"""Alerte de maintenance -> tâche (MAINT-2b), sur le moteur d'autonomie (AUTO-1).

Une alerte est une SUGGESTION : le système ne répare rien (niveau assisté, aucun exécuteur). La clôture est VÉRIFIÉE par recalcul : la tâche ne
s'acquitte que si, à la date du jour, l'alerte d'origine n'existe plus dans l'agence. Une personne qui dit « c'est fait » ne suffit pas.

Limites : la clé d'une tâche est celle de l'alerte, donc une alerte qui revient après clôture ne crée pas de nouvelle tâche (la tâche close reste
l'historique) ; les alertes elles-mêmes ne sont pas conservées, seul l'est ce qu'on en a fait (la tâche et ses événements).
"""
import datetime

from core.autonomie import ActionDef, Niveau, Risque, enregistrer_action
from core.maintenance import ELEVE, evaluer, evaluer_organisation
from core.models import Tache
from core.services import organisation_de
from core.taches import proposer

ACTION = "maintenance.traiter_alerte"
MOTIF_TOUJOURS_ACTIVE = "L'alerte existe toujours après recalcul : la tâche ne peut pas être close."
CODE_MAXIMUM = 100
CLE_MAXIMUM = 150  # `Tache.cle` tient en 200 caractères, préfixe compris


def aujourd_hui():
    return datetime.date.today()


def cle_de(code, cle_alerte):
    return f"maintenance:{code}:{cle_alerte}"


def _alerte_de_la_tache(tache):
    return tache.charge.get("alerte_code", ""), tache.charge.get("alerte_cle", "")


def verifier_cloture(tache):
    """Motif de refus, ou None si l'alerte d'origine n'existe plus dans l'agence de la tâche (recalcul à la date du jour)."""
    code, cle = _alerte_de_la_tache(tache)
    presentes = evaluer_organisation(tache.organisation, aujourd_hui()).alertes
    return MOTIF_TOUJOURS_ACTIVE if any(alerte.code == code and alerte.cle == cle for alerte in presentes) else None


def enregistrer():
    """Déclare l'action ; appelée une fois au démarrage de l'application."""
    enregistrer_action(ActionDef(code=ACTION, libelle="Traiter une alerte de maintenance", risque=Risque(), niveau_defaut=Niveau.ASSISTE,
                                 handler=None, verifier=verifier_cloture))


def proposer_depuis_alerte(user, code, cle, *, maintenant=None, aujourd_hui_=None):
    """(tâche, créée) pour l'alerte (`code`, `cle`) de l'agence de `user` ; LookupError si elle n'existe pas (ou est celle d'une autre agence)."""
    if len(code) > CODE_MAXIMUM or len(cle) > CLE_MAXIMUM:
        raise LookupError("alerte inconnue")
    evaluation = evaluer(user, aujourd_hui_ or aujourd_hui())
    alerte = next((a for a in evaluation.alertes if a.code == code and a.cle == cle), None)
    organisation = organisation_de(user)
    if alerte is None or organisation is None:
        raise LookupError("alerte inconnue")
    return proposer(ACTION, organisation, alerte.objet, titre=alerte.titre[:200], cle=cle_de(code, cle), priorite=1 if alerte.niveau == ELEVE else 3,
                    charge={"alerte_code": code, "alerte_cle": cle, "niveau": alerte.niveau}, maintenant=maintenant)


def taches_de_maintenance(user):
    """Les tâches de maintenance de l'agence de `user`, les plus récentes d'abord (c'est l'historique de ce qu'on a fait des alertes)."""
    organisation = organisation_de(user)
    if organisation is None:
        return Tache.objects.none()
    return Tache.objects.filter(organisation=organisation, code_action=ACTION).order_by("-cree_le", "id")
