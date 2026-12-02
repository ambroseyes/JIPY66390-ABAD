"""Annonce les échéances de conformité qui approchent (ou sont dépassées) : événement `echeance_conformite.approche.v1`, une fois par date.

    python manage.py detecter_echeances_conformite

À planifier chaque jour, puis `distribuer_evenements` et `executer_taches`. Rejouable sans effet : une échéance déjà annoncée ne l'est pas deux fois.
"""
from django.core.management.base import BaseCommand
from django.utils import timezone

from md_conformite.autonomie import DELAI_PREAVIS_JOURS, detecter_echeances


class Command(BaseCommand):
    help = "Annonce les échéances de conformité à traiter ; sans doublon."

    def handle(self, *args, **options):
        nombre = detecter_echeances(timezone.localdate())
        self.stdout.write(f"{nombre} échéance(s) annoncée(s) (horizon : {DELAI_PREAVIS_JOURS} jours, échéances dépassées comprises).")
