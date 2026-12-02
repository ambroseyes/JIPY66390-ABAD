"""Charge en BROUILLON les règles périodiques retenues par la matrice V2 (proposition non validée par un juriste).

    python manage.py charger_matrice_brouillons --a-blanc     # montre ce qui serait créé, n'écrit rien
    python manage.py charger_matrice_brouillons               # crée les brouillons absents

Aucune règle n'est activée : le moteur ne lit que les règles validées, et la validation exige la source lue, la date de consultation
et la référence du document du juriste. Une règle déjà présente n'est jamais modifiée.
"""
import logging

from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError

from md_conformite import matrice_brouillons

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Charge en brouillon les règles que la matrice V2 retient (rien n'est activé)."

    def add_arguments(self, parser):
        """Deux options : `--a-blanc` (ne rien écrire) et `--fichier` (autre fichier de données)."""
        parser.add_argument("--a-blanc", action="store_true", dest="a_blanc", help="Ne rien écrire, seulement compter.")
        parser.add_argument("--fichier", default=str(matrice_brouillons.DONNEES), help="Fichier de données (JSON).")

    def handle(self, *args, **options):
        """Importe les brouillons ; toute erreur de données ou de base devient une CommandError claire."""
        try:
            resultat = matrice_brouillons.importer_brouillons(matrice_brouillons.lire_donnees(options["fichier"]), a_blanc=options["a_blanc"])
        except ValueError as erreur:
            raise CommandError(str(erreur)) from erreur
        except DatabaseError as erreur:
            # Tout ou rien (transaction) : rien n'a été écrit. Le détail technique va au journal du serveur, jamais à l'écran.
            logger.exception("import des brouillons de la matrice refusé par la base")
            raise CommandError("Écriture impossible : la base a refusé l'import, rien n'a été écrit. "
                               "Le détail est dans le journal du serveur ; relancer la commande une fois la base rétablie.") from erreur
        verbe = "seraient créé(s)" if options["a_blanc"] else "créé(s)"
        self.stdout.write(f"{len(resultat.creees)} brouillon(s) {verbe}, {len(resultat.deja_presentes)} déjà présente(s).")
        self.stdout.write("Proposition NON validée par un juriste : aucune règle n'est activée.")
