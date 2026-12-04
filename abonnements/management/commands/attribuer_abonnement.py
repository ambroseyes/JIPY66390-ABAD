"""Attribue un plan en essai à une agence existante (exploitation). Refuse si l'agence a déjà un abonnement ; ne modifie aucune donnée métier."""
import logging

from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError
from django.utils import timezone

from abonnements.models import Plan
from abonnements.services import AbonnementRefuseError, souscrire_essai
from core.models import Organisation
from core.pannes import MESSAGE_INDISPONIBLE

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Attribue un plan (en essai) à une agence : attribuer_abonnement <id_agence> <code_plan>"

    def add_arguments(self, parser):
        parser.add_argument("organisation_id", type=int)
        parser.add_argument("code_plan")

    def handle(self, *args, **options):
        try:
            organisation = Organisation.objects.get(pk=options["organisation_id"])
            plan = Plan.objects.get(code=options["code_plan"])
        except (Organisation.DoesNotExist, Plan.DoesNotExist):
            raise CommandError("Agence ou plan introuvable.") from None
        except DatabaseError:
            logger.exception("attribution d'abonnement : base de données indisponible")
            raise CommandError(MESSAGE_INDISPONIBLE) from None
        try:
            abonnement = souscrire_essai(organisation, plan, timezone.localdate())
        except AbonnementRefuseError as refus:
            raise CommandError(str(refus)) from None
        self.stdout.write(f"Abonnement créé : {abonnement}")
