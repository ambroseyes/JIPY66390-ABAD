"""Crée les quatre offres du catalogue si elles n'existent pas. Additif et rejouable : un plan existant (même code) n'est jamais modifié."""
from django.core.management.base import BaseCommand
from django.db import transaction

from abonnements.catalogue_offres import OFFRES
from abonnements.models import FonctionnalitePlan, Plan, QuotaPlan


class Command(BaseCommand):
    help = "Sème le catalogue d'offres (Personnel, Professionnel, Équipe, Entreprise) sans rien écraser. Prix provisoires : voir docs/identites/OFFRES.md."

    def handle(self, *args, **options):
        crees = 0
        with transaction.atomic():
            for offre in OFFRES:
                plan, cree = Plan.objects.get_or_create(code=offre.code, defaults={
                    "nom": offre.nom, "prix_mensuel": offre.prix_mensuel, "famille": offre.famille, "rang": offre.rang, "preavis_jours": offre.preavis_jours})
                if not cree:
                    continue
                crees += 1
                QuotaPlan.objects.bulk_create([QuotaPlan(plan=plan, ressource=r, limite=n) for r, n in offre.quotas])
                FonctionnalitePlan.objects.bulk_create([FonctionnalitePlan(plan=plan, code=c) for c in offre.fonctionnalites])
        self.stdout.write(f"{crees} offre(s) créée(s), {len(OFFRES) - crees} déjà présente(s) laissée(s) intacte(s).")
