"""Récepteurs du journal de sécurité (SEC-19). Aucune valeur de champ n'est journalisée, seulement des noms et des identifiants."""
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.auth.signals import user_login_failed
from django.db.models.signals import m2m_changed, post_save, pre_save
from django.dispatch import receiver

from audit import context
from audit.models import Action, Resultat
from securite import garde_privileges
from securite.journal import consigner

Utilisateur = get_user_model()
APPLICATIONS_FINANCIERES = ("md_finance", "md_cptable")


def _privileges(user) -> dict:
    return {"is_staff": bool(user.is_staff), "is_superuser": bool(user.is_superuser)}


@receiver(pre_save, sender=Utilisateur, dispatch_uid="securite_garde_privileges")
def _garde_enregistrement(sender, instance, **kwargs):
    garde_privileges.verifier_avant_enregistrement(sender, instance, **kwargs)


@receiver(pre_save, sender=Utilisateur, dispatch_uid="securite_memoriser_privileges")
def _memoriser_privileges(sender, instance, raw=False, update_fields=None, **kwargs):
    touche = update_fields is None or {"is_staff", "is_superuser"} & set(update_fields)      # `last_login` seul ne coûte aucune requête
    avant = Utilisateur.objects.filter(pk=instance.pk).values("is_staff", "is_superuser").first() if instance.pk and not raw and touche else None
    instance._privileges_avant = avant


@receiver(post_save, sender=Utilisateur, dispatch_uid="securite_journal_privileges")
def _journaliser_privileges(sender, instance, created, raw=False, **kwargs):
    if raw:
        return
    avant = getattr(instance, "_privileges_avant", None)
    apres = _privileges(instance)
    if (created and (apres["is_staff"] or apres["is_superuser"])) or (avant is not None and {k: bool(v) for k, v in avant.items()} != apres):
        consigner(Action.COMPTE_PRIVILEGIE, objet_type="auth.user", objet_id=instance.pk,
                  details={"creation": bool(created), "apres": apres, **({} if avant is None else {"avant": {k: bool(v) for k, v in avant.items()}})})


for _relation in (Utilisateur.groups.through, Utilisateur.user_permissions.through, Group.permissions.through):
    m2m_changed.connect(garde_privileges.verifier_relations, sender=_relation, dispatch_uid=f"securite_garde_{_relation._meta.label_lower}")


@receiver(m2m_changed, sender=Utilisateur.groups.through, dispatch_uid="securite_journal_groupes")
@receiver(m2m_changed, sender=Utilisateur.user_permissions.through, dispatch_uid="securite_journal_permissions")
@receiver(m2m_changed, sender=Group.permissions.through, dispatch_uid="securite_journal_permissions_groupe")
def _journaliser_permissions(sender, instance, action, pk_set=None, **kwargs):
    if action in ("post_add", "post_remove", "post_clear"):
        consigner(Action.PERMISSIONS_MODIFIEES, objet_type=type(instance)._meta.label_lower, objet_id=instance.pk,
                  details={"relation": sender._meta.label_lower, "operation": action, "nombre": len(pk_set) if pk_set is not None else None})


@receiver(user_login_failed, dispatch_uid="securite_connexion_admin_echouee")
def _journaliser_echec_administration(sender, credentials, request=None, **kwargs):
    """Les échecs de la connexion de l'application sont déjà journalisés par la vue ; ici ceux de l'administration (aucun identifiant ni mot de passe)."""
    if request is None or not request.path.startswith("/admin"):
        return
    consigner(Action.CONNEXION, request=request, resultat=Resultat.ECHEC, details={"canal": "administration"})


@receiver(post_save, dispatch_uid="securite_modification_financiere")
def _journaliser_modification_financiere(sender, instance, created, raw=False, **kwargs):
    requete = context.current_request()
    if raw or requete is None or sender._meta.app_label not in APPLICATIONS_FINANCIERES:
        return
    if not getattr(getattr(requete, "user", None), "is_authenticated", False):
        return
    consigner(Action.MODIFICATION_FINANCIERE, request=requete, objet_type=sender._meta.label_lower, objet_id=instance.pk,
              details={"creation": bool(created)})
