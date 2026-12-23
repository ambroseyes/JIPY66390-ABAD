"""Activation, désactivation et état de la protection RLS. À lancer avec le rôle PROPRIÉTAIRE (celui des migrations), jamais le rôle d'exécution.

    manage.py rls statut                     état de chaque table du lot (code 1 si discordance avec RLS_ENABLED)
    manage.py rls activer [--candidates]     ENABLE + FORCE du lot 1 ; exige RLS_ENABLED=true (sinon l'application ne verrait plus rien)
    manage.py rls desactiver [--candidates]  coupe la protection (ordre d'exploitation : désactiver ICI, puis couper RLS_ENABLED)

Ordre de mise en service : 1) RLS_ENABLED=true et redéploiement (les requêtes posent déjà le contexte) ; 2) `rls activer` ; 3) recette.
Retour arrière : `rls desactiver`, puis RLS_ENABLED=false. Rien ne supprime de donnée ni de politique.
"""
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection

from isolation_rls import registre, sql


class Command(BaseCommand):
    help = "État, activation et désactivation de la protection Row-Level Security."

    def add_arguments(self, parser):
        parser.add_argument("action", choices=["statut", "activer", "desactiver"])
        parser.add_argument("--candidates", action="store_true", help="inclut aussi les tables candidates (essais et recette ; hors lot 1)")
        parser.add_argument("--forcer", action="store_true", help="activer même si RLS_ENABLED est coupé (essais uniquement)")

    def handle(self, *args, action, candidates, forcer, **options):
        if connection.vendor != "postgresql":
            self.stdout.write("Moteur non PostgreSQL : rien à faire.")
            return
        tables = registre.TOUTES if candidates else registre.LOT_1
        actif = bool(getattr(settings, "RLS_ENABLED", False))
        if action == "activer":
            if not actif and not forcer:
                raise CommandError("RLS_ENABLED est coupé : activer RLS ici ferait disparaître les données pour l'application.")
            for entree in tables:
                sql.creer_politiques(connection, entree)
                sql.activer(connection, entree)
        elif action == "desactiver":
            for entree in tables:
                sql.desactiver(connection, entree)
        discordance = False
        for entree in tables:
            etat = sql.etat(connection, entree)
            self.stdout.write(f"{entree.table}: {'table absente' if etat is None else 'enable={} force={} politiques={}'.format(*etat)}")
            discordance = discordance or (etat is not None and bool(etat[0] and etat[1]) != actif and entree in registre.LOT_1)
        if action == "statut" and discordance:
            raise CommandError("discordance entre RLS_ENABLED et l'état des tables")
