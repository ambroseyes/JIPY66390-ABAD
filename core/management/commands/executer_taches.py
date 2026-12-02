"""Fait avancer le moteur de tâches : récupère les tâches bloquées, escalade les décisions en retard, exécute les tâches validées et dues.

    python manage.py executer_taches

À planifier à intervalle régulier. Sort avec une erreur tant qu'une tâche est « échouée » : elle demande une personne (reprendre ou annuler).
Le message ne donne que le code d'action et l'identifiant, jamais le contenu.
"""
from django.core.management.base import BaseCommand, CommandError

from core.models import Tache
from core.taches import escalader_en_retard, executer_taches, recuperer_bloquees


class Command(BaseCommand):
    help = "Récupère, escalade et exécute les tâches ; échoue s'il reste des tâches échouées."

    def handle(self, *args, **options):
        recuperees = recuperer_bloquees()
        escaladees = escalader_en_retard()
        resume = executer_taches()
        self.stdout.write(f"{resume.executees} tâche(s) exécutée(s) ({resume.reussies} réussie(s), {resume.reessais} à réessayer, "
                          f"{resume.echecs} échouée(s)), {escaladees} escaladée(s), {recuperees} récupérée(s).")
        echouees = list(Tache.objects.filter(statut="echouee").order_by("cree_le")[:20])
        if echouees:
            detail = "; ".join(f"{tache.code_action} {tache.pk}" for tache in echouees)
            raise CommandError(f"{Tache.objects.filter(statut='echouee').count()} tâche(s) échouée(s) à reprendre ou annuler : {detail}")
