import os

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from core.demo import graine


class Command(BaseCommand):
    help = ("Crée (ou complète) la plateforme de démonstration : agences, utilisateurs de chaque rôle et données "
            "fictives pour chaque module. N'efface ni ne modifie jamais rien ; relançable sans effet.")

    def add_arguments(self, parser):
        parser.add_argument("--with-admin", action="store_true", help="crée aussi un administrateur du site d'administration")

    def handle(self, *args, **options):
        if not (settings.DEMO_MODE or settings.DEBUG):
            raise CommandError("Refusé : ce jeu de données n'est destiné qu'à une plateforme de démonstration. "
                               "Définir DJANGO_DEMO_MODE=true (jamais sur une vraie production).")
        try:
            choisi = graine.mot_de_passe_choisi(os.environ.get("DEMO_PASSWORD", ""))
        except ValueError as erreur:
            raise CommandError(str(erreur)) from None
        graine.semer(ecrire=self.stdout.write, choisi=choisi, avec_admin=options["with_admin"])
