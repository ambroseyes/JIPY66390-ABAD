"""Charge en BROUILLON les règles périodiques retenues par la matrice V2 (proposition non validée par un juriste).

    python manage.py charger_matrice_brouillons --a-blanc     # montre ce qui serait créé, n'écrit rien
    python manage.py charger_matrice_brouillons               # crée les brouillons absents

Aucune règle n'est activée : le moteur ne lit que les règles validées, et la validation exige la source lue, la date de consultation
et la référence du document du juriste. Une règle déjà présente n'est jamais modifiée.
"""
from django.core.management.base import BaseCommand, CommandError

from md_conformite import matrice_brouillons


class Command(BaseCommand):
    help = "Charge en brouillon les règles que la matrice V2 retient (rien n'est activé)."

    def add_arguments(self, parser):
        parser.add_argument("--a-blanc", action="store_true", dest="a_blanc", help="Ne rien écrire, seulement compter.")
        parser.add_argument("--fichier", default=str(matrice_brouillons.DONNEES), help="Fichier de données (JSON).")

    def handle(self, *args, **options):
        try:
            resultat = matrice_brouillons.importer(matrice_brouillons.lire_donnees(options["fichier"]), a_blanc=options["a_blanc"])
        except ValueError as erreur:
            raise CommandError(str(erreur)) from erreur
        verbe = "seraient créé(s)" if options["a_blanc"] else "créé(s)"
        self.stdout.write(f"{len(resultat.creees)} brouillon(s) {verbe}, {len(resultat.deja_presentes)} déjà présente(s).")
        self.stdout.write("Proposition NON validée par un juriste : aucune règle n'est activée.")
