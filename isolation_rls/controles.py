"""Contrôle système : le réglage RLS_ENABLED et l'état des tables doivent concorder.

Exécuté par `manage.py check --database default` (les contrôles de base de données ne tournent pas sans cette option).
Tables protégées alors que le réglage est coupé : l'application ne verrait plus rien (E001, bloquant).
Réglage activé alors que des tables du lot ne sont pas protégées : défense absente (W001, avertissement).
"""
from django.conf import settings
from django.core.checks import Error, Tags, Warning, register
from django.db import connections


@register(Tags.database)
def concordance_rls(app_configs, databases=None, **kwargs):
    from isolation_rls import registre, sql
    messages = []
    for alias in databases or ():
        connexion = connections[alias]
        if connexion.vendor != "postgresql":
            continue
        actif = bool(getattr(settings, "RLS_ENABLED", False))
        for entree in registre.LOT_1:
            etat = sql.etat(connexion, entree)
            if etat is None:
                continue
            protegee = etat[0] and etat[1]
            if protegee and not actif:
                messages.append(Error(f"RLS est activé sur {entree.table} mais RLS_ENABLED est coupé : l'application ne verrait aucune ligne.", id="isolation_rls.E001"))
            elif actif and not protegee:
                messages.append(Warning(f"RLS_ENABLED est actif mais {entree.table} n'est pas protégée (lancer `manage.py rls activer`).", id="isolation_rls.W001"))
    return messages
