"""Cartographie, en LECTURE SEULE, des comptes existants et de leurs ambiguïtés (voir core/diagnostic_comptes.py).

    python manage.py diagnostiquer_comptes [--json]

Ne modifie rien, ne fusionne jamais deux comptes. La sortie ne contient que des identifiants numériques, jamais d'adresse ni de nom.
"""
import json
from collections import Counter

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from core.diagnostic_comptes import diagnostiquer
from core.models import Membre, Organisation


class Command(BaseCommand):
    help = "Diagnostic en lecture seule des comptes (sans agence, doublons d'e-mail, agences sans gérant ou sans abonnement…)."

    def add_arguments(self, parser):
        parser.add_argument("--json", action="store_true", help="Sortie JSON.")

    def handle(self, *args, **options):
        constats = diagnostiquer()
        totaux = {"comptes": get_user_model().objects.count(), "agences": Organisation.objects.count(), "adhesions": Membre.objects.count()}
        if options["json"]:
            self.stdout.write(json.dumps({"totaux": totaux, "constats": [c.en_dict() for c in constats]}, default=list))
            return
        self.stdout.write(f"{totaux['comptes']} comptes, {totaux['agences']} agences, {totaux['adhesions']} adhésions (lecture seule).")
        for (code, gravite), n in sorted(Counter((c.code, c.gravite) for c in constats).items()):
            self.stdout.write(f"  [{gravite}] {code} : {n}")
        self.stdout.write("Aucune modification n'a été faite ; les ambiguïtés se résolvent par décision humaine, jamais par fusion automatique.")
