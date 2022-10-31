from django.contrib.auth.models import User



class EmailAuthBackend(object):     

    """
    Authentification utilisant une adresse email
    """
    def authenticate(self, request, cls_model, username=None, password=None):
        try:
            user = cls_model.objects.get(email=username)
            if user.check_password(password):
                return user
            return None
        except cls_model.DoesNotExist:
            return None

    def get_user(self, cls_model, user_id):
        try:
            return cls_model.objects.get(pk=user_id)
        except cls_model.DoesNotExist:
            return None