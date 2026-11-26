"""Phase 7, P7.1 : propose en BROUILLON les relances des loyers en retard. Rien n'est envoyé, une personne doit valider.

    python manage.py proposer_relances_loyer --a-blanc    # compte ce qui serait proposé, n'écrit rien (toujours autorisé)
    python manage.py proposer_relances_loyer              # crée les brouillons ; refusé tant que DJANGO_PROPOSER_RELANCES n'est pas « true »
    python manage.py proposer_relances_loyer --si-active  # pour un planificateur : sort sans erreur et sans rien écrire tant que c'est désactivé

À lancer par un planificateur (cron) une fois le pilote et le cadre d'usage décidés : aucun planificateur n'est installé ici. Chaque
brouillon est « proposé automatiquement » et ne peut être marqué envoyé ou envoyé par e-mail qu'après validation par une personne.
"""
import logging

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError
from django.utils import timezone

from md_locative.propositions import PLAFOND_PAR_EXECUTION, proposer_relances

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    """Commande d'administration : propose des brouillons de relance, sans jamais rien envoyer."""

    help = "Propose en brouillon les relances de loyer (rien n'est envoyé, validation humaine obligatoire)."

    def add_arguments(self, parser):
        """Deux options : `--a-blanc` (compter sans écrire) et `--si-active` (sortir sans erreur tant que l'interrupteur est coupé)."""
        parser.add_argument("--a-blanc", action="store_true", dest="a_blanc", help="Ne rien écrire, seulement compter.")
        parser.add_argument("--si-active", action="store_true", dest="si_active",
                            help="Tâche planifiée : si l'interrupteur est coupé, sortir sans erreur et sans rien écrire.")

    def handle(self, *args, **options):
        """Refuse d'écrire tant que l'interrupteur est coupé ; toute panne de base devient une CommandError claire (tout ou rien)."""
        if not options["a_blanc"] and not settings.RELANCES_AUTOMATIQUES_ACTIVES:
            if options["si_active"]:   # une tâche planifiée ne doit pas échouer chaque jour tant que la fonction est coupée
                self.stdout.write("Propositions automatiques désactivées : rien n'a été fait. Pour les activer, définir DJANGO_PROPOSER_RELANCES=true.")
                return
            raise CommandError("Les propositions automatiques de relances sont désactivées : définir DJANGO_PROPOSER_RELANCES=true "
                               "pour les activer (essayer d'abord avec --a-blanc).")
        try:
            resultat = proposer_relances(timezone.localdate(), a_blanc=options["a_blanc"], plafond=PLAFOND_PAR_EXECUTION)
        except DatabaseError as erreur:
            logger.exception("proposition des relances refusée par la base")
            raise CommandError("Écriture impossible : la base a refusé l'opération, rien n'a été écrit. "
                               "Le détail est dans le journal du serveur ; relancer une fois la base rétablie.") from erreur
        verbe = "seraient proposé(s)" if options["a_blanc"] else "proposé(s)"
        self.stdout.write(f"{len(resultat.creees)} brouillon(s) {verbe}, {len(resultat.deja_presentes)} déjà présent(s).")
        if resultat.plafond_atteint:
            self.stdout.write(f"Plafond de {PLAFOND_PAR_EXECUTION} propositions par exécution atteint : relancer pour la suite.")
        self.stdout.write("Rien n'a été envoyé : chaque brouillon attend une validation humaine avant tout envoi.")
