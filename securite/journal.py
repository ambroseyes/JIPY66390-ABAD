"""Journal de sécurité centralisé : une seule piste, `audit.AuditEvent` (ajout seul, ADR-0006).

Chaque événement porte : identifiant (clé), date UTC (horodatage), acteur, organisation, action, ressource (type, identifiant), résultat,
adresse, identifiant de corrélation (celui de la requête). Les détails sont filtrés : `audit.services` refuse toute clé évoquant un
mot de passe, un jeton, un secret ou une clé ; ce module n'y met jamais de code, de secret, de cookie ni de contenu de document.
"""
from audit import context
from audit.models import Action, Resultat
from audit.services import record


def consigner(action, *, request=None, user=None, resultat=Resultat.SUCCES, objet_type="", objet_id="", details=None):
    """Enregistre un événement ; sans requête explicite, utilise la requête en cours (signaux, services)."""
    requete = request if request is not None else context.current_request()
    return record(action, request=requete, user=user, resultat=resultat, objet_type=objet_type, objet_id=objet_id, details=details)


def acteur_courant():
    """L'utilisateur authentifié de la requête en cours, ou None (commande de gestion, shell, tâche)."""
    requete = context.current_request()
    utilisateur = getattr(requete, "user", None)
    return utilisateur if getattr(utilisateur, "is_authenticated", False) else None


__all__ = ["Action", "Resultat", "acteur_courant", "consigner"]
