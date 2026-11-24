from django.contrib.auth import get_user_model


class EmailAuthBackend:
    """Authentification par adresse e-mail.

    Un compte désactivé (is_active faux) ne peut ni s'authentifier ni conserver une session : désactiver l'accès
    d'un membre doit réellement le déconnecter. Deux comptes qui partagent une adresse (l'unicité n'est pas garantie
    en base, SEC-12) sont refusés plutôt que de provoquer une erreur 500.
    """

    def authenticate(self, request, username=None, password=None):
        if not username or not password:
            return None
        user_model = get_user_model()
        try:
            user = user_model.objects.get(email=username)
        except (user_model.DoesNotExist, user_model.MultipleObjectsReturned):
            return None
        if user.is_active and user.check_password(password):
            return user
        return None

    def get_user(self, user_id):
        if user_id is None:
            return None
        user_model = get_user_model()
        try:
            user = user_model.objects.get(pk=user_id)
        except user_model.DoesNotExist:
            return None
        return user if user.is_active else None
