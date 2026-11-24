from django.contrib.auth import get_user_model
from django.db.models.signals import post_save
from django.dispatch import receiver

from core.services import creer_organisation_pour


@receiver(post_save, sender=get_user_model(), dispatch_uid="core_organisation_du_nouveau_compte")
def organisation_du_nouveau_compte(sender, instance, created, raw=False, **kwargs):
    """Un compte créé reçoit son agence dont il est le gérant. `raw` : pas pendant le chargement de fixtures."""
    if created and not raw:
        creer_organisation_pour(instance)
