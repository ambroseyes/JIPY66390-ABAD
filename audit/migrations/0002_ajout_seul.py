"""Rend la table d'audit réellement en ajout seul au niveau de la base (ADR-0006).

SQLite : déclencheurs qui refusent tout UPDATE et tout DELETE, y compris les requêtes qui contournent l'ORM.
Autres moteurs : rien n'est installé ici ; l'ajout seul n'y repose que sur l'application (PermissionError)
tant qu'un déclencheur PostgreSQL n'a pas été écrit et testé (Phase 4, décision D4). Ne pas considérer la
table comme protégée contre un accès direct à la base sur ces moteurs.
"""
from django.db import migrations

TABLE = "audit_auditevent"
MESSAGE = "audit: table en ajout seul"


def installer(apps, schema_editor):
    if schema_editor.connection.vendor != "sqlite":
        return
    for operation in ("UPDATE", "DELETE"):
        schema_editor.execute(
            f"CREATE TRIGGER {TABLE}_no_{operation.lower()} BEFORE {operation} ON {TABLE} "
            f"BEGIN SELECT RAISE(ABORT, '{MESSAGE}'); END;"
        )


def retirer(apps, schema_editor):
    if schema_editor.connection.vendor != "sqlite":
        return
    for operation in ("update", "delete"):
        schema_editor.execute(f"DROP TRIGGER IF EXISTS {TABLE}_no_{operation};")


class Migration(migrations.Migration):
    dependencies = [("audit", "0001_initial")]
    operations = [migrations.RunPython(installer, retirer)]
