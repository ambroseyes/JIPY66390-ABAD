"""RLS, premier lot : fonctions de contexte, politiques SELECT/INSERT/UPDATE/DELETE, et activation SEULEMENT si RLS_ENABLED.

PostgreSQL uniquement (sans effet sous SQLite). Réversible : l'inverse désactive RLS, supprime les politiques puis les fonctions.
Les politiques sont créées dans tous les cas mais restent SANS EFFET tant que la table n'est pas activée : un déploiement avec RLS_ENABLED
coupé (valeur par défaut) ne change rien au comportement. L'activation se fait ensuite par `manage.py rls activer` (voir cette commande).
"""
from django.conf import settings
from django.db import migrations

from isolation_rls import registre, sql


def installer(apps, schema_editor):
    connexion = schema_editor.connection
    if connexion.vendor != "postgresql":
        return
    sql.installer_fonctions(connexion)
    for entree in registre.LOT_1:
        sql.creer_politiques(connexion, entree)
        if getattr(settings, "RLS_ENABLED", False):
            sql.activer(connexion, entree)


def retirer(apps, schema_editor):
    connexion = schema_editor.connection
    if connexion.vendor != "postgresql":
        return
    for entree in registre.TOUTES:      # lot 1 et candidates éventuellement activées par la commande : aucune politique ne doit rester sur les fonctions
        if sql.etat(connexion, entree) is not None:
            sql.desactiver(connexion, entree)
            sql.supprimer_politiques(connexion, entree)
    sql.supprimer_fonctions(connexion)


class Migration(migrations.Migration):
    dependencies = [("comptes", "0002_propriete_organisation")]
    operations = [migrations.RunPython(installer, retirer)]
