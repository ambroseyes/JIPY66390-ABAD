"""Jetons à usage unique : réinitialisation (durée courte) et activation d'un compte créé par l'exploitation (durée propre).

Les deux sont des jetons Django (HMAC lié au mot de passe, à la dernière connexion et à l'e-mail : ils meurent dès qu'on s'en sert).
Le sel de l'activation diffère : un jeton de réinitialisation n'est jamais reconnu comme jeton d'activation, et inversement.
"""
from django.conf import settings
from django.contrib.auth.tokens import (
    PasswordResetTokenGenerator,
    default_token_generator,
)
from django.utils.crypto import constant_time_compare
from django.utils.http import base36_to_int


class GenerateurActivation(PasswordResetTokenGenerator):
    key_salt = "accounts.jetons.GenerateurActivation"

    def check_token(self, user, token):
        if not (user and token):
            return False
        try:
            horodatage = base36_to_int(token.split("-")[0])
        except (ValueError, IndexError):
            return False
        if not constant_time_compare(self._make_token_with_timestamp(user, horodatage, self.secret), token):
            return False
        return (self._num_seconds(self._now()) - horodatage) <= settings.ACTIVATION_TIMEOUT


generateur_activation = GenerateurActivation()


class GenerateurCombine:
    """Accepte un jeton de réinitialisation ou d'activation encore valable ; ne fabrique que des jetons de réinitialisation."""

    def make_token(self, user):
        return default_token_generator.make_token(user)

    def check_token(self, user, token):
        return default_token_generator.check_token(user, token) or generateur_activation.check_token(user, token)
