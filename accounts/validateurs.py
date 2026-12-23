"""Validateurs de mot de passe propres au projet."""
from django.core.exceptions import ValidationError


class LongueurMaximaleValidator:
    """Borne la longueur (ASVS : au moins 64 caractères permis, plus de 128 refusés) pour qu'un mot de passe démesuré ne serve pas à épuiser le serveur."""

    def __init__(self, max_length: int = 128):
        self.max_length = max_length

    def validate(self, password, user=None):
        if len(password) > self.max_length:
            raise ValidationError(f"Ce mot de passe est trop long : {self.max_length} caractères au plus.", code="password_too_long")

    def get_help_text(self):
        return f"Votre mot de passe peut contenir jusqu'à {self.max_length} caractères."
