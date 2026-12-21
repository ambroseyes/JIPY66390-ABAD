from django.contrib.auth import get_user_model
from django.contrib.auth.signals import user_logged_in, user_logged_out
from django.db.models.signals import post_save
from django.dispatch import receiver

from core import reacceptation, sessions  # noqa: F401 - `reacceptation` branche la vérification des CGU à l'ouverture de session
from core.services import creer_organisation_pour


@receiver(post_save, sender=get_user_model(), dispatch_uid="core_organisation_du_nouveau_compte")
def organisation_du_nouveau_compte(sender, instance, created, raw=False, **kwargs):
    """Un compte créé reçoit son agence dont il est le gérant. `raw` : pas pendant le chargement de fixtures.

    Un appelant qui place lui-même le compte dans une agence (jeu de démo) pose `sans_agence_automatique = True`
    sur l'instance avant de l'enregistrer : aucune agence vide n'est alors créée, donc rien à retirer ensuite.
    """
    if created and not raw and not getattr(instance, "sans_agence_automatique", False):
        creer_organisation_pour(instance)


@receiver(user_logged_in, dispatch_uid="core_session_ouverte")
def session_ouverte(sender, request, user, **kwargs):
    """IAM-6 : la session qui vient de s'ouvrir est notée pour pouvoir être listée et fermée."""
    if request is not None and getattr(request, "session", None) is not None:
        sessions.enregistrer(user, request.session.session_key)


@receiver(user_logged_out, dispatch_uid="core_session_fermee")
def session_fermee(sender, request, user, **kwargs):
    if request is not None and getattr(request, "session", None) is not None:
        sessions.oublier(request.session.session_key)
