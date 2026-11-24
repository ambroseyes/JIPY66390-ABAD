"""Journalise l'effacement réel d'un objet métier par un utilisateur connecté."""
from django.db.models.signals import post_delete
from django.dispatch import receiver

from audit import context
from audit.models import Action
from audit.services import record

BUSINESS_APP_PREFIXES = ("md_",)


@receiver(post_delete, dispatch_uid="audit_suppression_objet_metier")
def journaliser_la_suppression(sender, instance, **kwargs):
    request = context.current_request()
    if request is None or not sender._meta.app_label.startswith(BUSINESS_APP_PREFIXES):
        return
    if not getattr(getattr(request, "user", None), "is_authenticated", False):
        return
    match = getattr(request, "resolver_match", None)
    record(Action.SUPPRESSION, request=request, objet_type=sender._meta.label_lower, objet_id=instance.pk,
           details={"route": getattr(match, "url_name", None) or ""})
