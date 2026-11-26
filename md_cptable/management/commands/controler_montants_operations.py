"""D1 : contrôle, en LECTURE SEULE, des débits et crédits des opérations diverses avant la migration en décimal.

    python manage.py controler_montants_operations

Dit combien d'opérations sont lisibles et liste, par motif, les identifiants de celles qui ne le sont pas (jamais leurs valeurs : un texte
saisi au mauvais endroit peut être une donnée personnelle). Sort avec une erreur s'il y a une anomalie : la migration de ces colonnes
refuserait de s'appliquer. À lancer sur chaque base réelle avant de migrer ; corriger les opérations signalées depuis l'application.
"""
import logging

from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError, connection

from md_cptable.controle_montants import analyser, resume_des_anomalies
from md_cptable.models import OPERATION_DIVERSE

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    """Commande d'administration : contrôle de lecture seule, aucune écriture."""

    help = "Contrôle (lecture seule) les débits et crédits des opérations diverses avant leur conversion en décimal."

    def handle(self, *args, **options):
        table = connection.ops.quote_name(OPERATION_DIVERSE._meta.db_table)
        try:
            with connection.cursor() as curseur:
                curseur.execute(f"SELECT id, debit, credit FROM {table} ORDER BY id")   # noqa: S608 - nom de table issu du modèle
                lignes = curseur.fetchall()
        except DatabaseError as erreur:
            logger.error("controler_montants_operations : lecture impossible (%s)", type(erreur).__name__)
            raise CommandError("Lecture impossible de la table des opérations diverses : rien n'a été modifié. "
                               "Vérifier que la base est accessible et que les migrations sont appliquées.") from None
        analyse = analyser(lignes)
        if analyse.anomalies:
            self.stdout.write(resume_des_anomalies(analyse))
            raise CommandError("Anomalies à corriger depuis l'application avant la migration : la migration de ces colonnes "
                               "refuserait de s'appliquer. Rien n'a été modifié.")
        self.stdout.write(f"{analyse.total} opération(s) examinée(s) : aucune anomalie. Rien n'a été modifié.")
