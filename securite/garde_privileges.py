"""Garde contre l'élévation de privilège, appliquée à toute écriture déclenchée par une requête web.

Dans une requête, seul un super-utilisateur actif peut créer un compte is_staff / is_superuser, donner ces privilèges, ou modifier les
permissions et groupes d'un compte. Un membre d'agence, un gérant ou un membre du personnel sans cette qualité reçoit un refus, journalisé.
Hors requête (commande `createsuperuser`, shell, migrations) la garde ne s'applique pas : l'opérateur est identifié par l'accès au serveur.
"""
import logging

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied

from audit import context
from securite.journal import Action, Resultat, consigner

logger = logging.getLogger("securite.privileges")

CHAMPS_PRIVILEGE = ("is_staff", "is_superuser")


def _requete_non_privilegiee():
    """La requête en cours si son auteur n'est pas super-utilisateur actif ; None hors requête ou si l'auteur l'est."""
    requete = context.current_request()
    if requete is None:
        return None
    auteur = getattr(requete, "user", None)
    if not getattr(auteur, "is_authenticated", False):
        return requete
    # Relu en base : l'objet de la requête peut être celui qu'on est en train de modifier (`request.user.is_superuser = True; request.user.save()`).
    est_superutilisateur = get_user_model().objects.filter(pk=auteur.pk, is_active=True, is_superuser=True).exists()
    return None if est_superutilisateur else requete


def _privileges_accordes(instance) -> dict:
    """Les privilèges que l'écriture ajoute (comparés à la base ; tous ceux demandés pour une création)."""
    modele = get_user_model()
    avant = modele.objects.filter(pk=instance.pk).values(*CHAMPS_PRIVILEGE).first() if instance.pk else None
    return {champ: True for champ in CHAMPS_PRIVILEGE if getattr(instance, champ) and not (avant and avant[champ])}


def verifier_avant_enregistrement(sender, instance, raw=False, update_fields=None, **kwargs):
    if raw or (update_fields is not None and not set(CHAMPS_PRIVILEGE) & set(update_fields)):
        return
    accordes = _privileges_accordes(instance) if context.current_request() is not None else {}
    requete = _requete_non_privilegiee() if accordes else None
    if requete is not None:
        consigner(Action.ELEVATION_REFUSEE, request=requete, resultat=Resultat.REFUS, objet_type="auth.user", objet_id=instance.pk or "",
                  details={"privileges": sorted(accordes)})
        raise PermissionDenied("Seul un super-utilisateur peut accorder un privilège d'administration.")


def verifier_relations(sender, instance, action, pk_set=None, reverse=False, **kwargs):
    """Groupes et permissions d'un compte, permissions d'un groupe : ajout, retrait ou vidage réservés aux super-utilisateurs."""
    if action not in ("pre_add", "pre_remove", "pre_clear"):
        return
    requete = _requete_non_privilegiee()
    if requete is None:
        return
    # Cette écriture se déroule dans le bloc atomique de l'ajout : l'annulation peut emporter la ligne d'audit ; la ligne de journal applicatif reste.
    logger.warning("élévation refusée : relation=%s opération=%s cible=%s", sender._meta.label_lower, action, instance.pk)
    consigner(Action.ELEVATION_REFUSEE, request=requete, resultat=Resultat.REFUS, objet_type=type(instance)._meta.label_lower,
              objet_id=instance.pk or "", details={"relation": sender._meta.label_lower, "operation": action})
    raise PermissionDenied("Seul un super-utilisateur peut modifier les groupes et permissions.")
