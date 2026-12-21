"""Interface fine vers `abonnements.services` (offre et quotas) : cette app ne lit jamais les plans directement, et ne simule aucun paiement."""
from abonnements import services as abonnements
from core.models import TypeCompte
from core.politiques import InvitationRefuseeError

FONCTIONNALITE_REQUISE = {TypeCompte.EQUIPE: "equipe", TypeCompte.ENTREPRISE: "entreprise"}

COUT = ("Aucun frais n'est prélevé par cette transformation : le type de compte et l'offre sont indépendants. "
        "Un changement d'offre éventuel se fait séparément, depuis « Offre et abonnement ».")


def blocage_d_offre(organisation, type_cible: str) -> str | None:
    """Message si l'offre de l'agence n'inclut pas la fonctionnalité du type visé ; None sinon (sans abonnement : rien n'est restreint)."""
    code = FONCTIONNALITE_REQUISE.get(type_cible)
    if code is None:
        return None
    try:
        if abonnements.fonctionnalite_active(organisation, code):
            return None
    except abonnements.AbonnementRefuseError as refus:
        return str(refus)
    return f"Votre offre actuelle ne comprend pas la fonctionnalité « {code} » : passez d'abord à une offre qui l'inclut."


def blocage_de_places(organisation) -> str | None:
    """Message si l'agence n'a plus de place pour un utilisateur de plus (quota de l'offre) ; None sinon."""
    try:
        abonnements.garde_invitation(organisation)
    except (InvitationRefuseeError, abonnements.AbonnementRefuseError) as refus:
        return str(refus)
    return None
