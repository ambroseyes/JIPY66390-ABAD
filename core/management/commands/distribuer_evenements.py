"""Distribue les événements métier non distribués aux abonnés (ADR-0007). À planifier ; sans effet s'il n'y a rien à faire.

    python manage.py distribuer_evenements

Sort avec une erreur s'il existe des livraisons abandonnées (après plusieurs tentatives) : elles demandent une personne.
Le message ne donne que le nom de l'abonné, le type de l'événement et son identifiant, jamais le contenu.
"""
from django.core.management.base import BaseCommand, CommandError

from core.evenements import MAX_TENTATIVES, distribuer, livraisons_en_echec


class Command(BaseCommand):
    help = "Distribue les événements métier en attente aux abonnés ; échoue si une livraison est abandonnée."

    def handle(self, *args, **options):
        resume = distribuer()
        self.stdout.write(f"{resume.evenements} événement(s) traité(s), {resume.livrees} livraison(s) réussie(s), "
                          f"{resume.echecs} en échec ce passage.")
        abandonnees = list(livraisons_en_echec())
        if abandonnees:
            lignes = "; ".join(f"{li.abonne} ({li.evenement.type} {li.evenement_id})" for li in abandonnees)
            raise CommandError(f"{len(abandonnees)} livraison(s) abandonnée(s) après {MAX_TENTATIVES} tentatives : {lignes}")
