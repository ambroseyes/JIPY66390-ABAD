"""Récupération : un opérateur ayant accès au serveur réinitialise le second facteur d'un compte qui a perdu appareil ET codes de secours.

L'événement est journalisé (MFA_REINITIALISE). Le compte réenrôle à sa prochaine ouverture de l'administration.
"""
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from securite import mfa


class Command(BaseCommand):
    help = "Réinitialise le second facteur (TOTP et codes de secours) d'un compte, par son nom d'utilisateur."

    def add_arguments(self, parser):
        parser.add_argument("username")

    def handle(self, *args, username, **options):
        try:
            user = get_user_model().objects.get(**{get_user_model().USERNAME_FIELD: username})
        except get_user_model().DoesNotExist:
            raise CommandError("Compte introuvable.") from None
        existait = mfa.reinitialiser(user)
        self.stdout.write("Second facteur réinitialisé." if existait else "Ce compte n'avait pas de second facteur.")
