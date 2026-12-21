"""Toute ouverture de session (mot de passe ou fournisseur) compte comme authentification récente pour les actions sensibles."""
from django.contrib.auth.signals import user_logged_in
from django.dispatch import receiver

from identites import reauth


@receiver(user_logged_in, dispatch_uid="identites_horodatage_authentification")
def _horodater(sender, request, user, **_kwargs):
    if request is not None:
        reauth.marquer(request)
