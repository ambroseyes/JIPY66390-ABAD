"""Ajout seul de la table d'audit sur PostgreSQL (équivalent de la migration 0002 pour SQLite).

Déclencheurs qui refusent UPDATE, DELETE et TRUNCATE, y compris pour les requêtes qui contournent l'ORM.

Limite à connaître : le propriétaire de la table (ou un super-utilisateur) peut supprimer ces déclencheurs.
En production, séparer le rôle qui migre (propriétaire) du rôle d'exécution de l'application, et ne donner à
ce dernier que SELECT et INSERT sur audit_auditevent (voir docs/ops/POSTGRESQL.md). Ces déclencheurs sont la
seconde ligne de défense, pas la première.
"""
from django.db import migrations

TABLE = "audit_auditevent"
FUNCTION = "audit_auditevent_ajout_seul"

INSTALL = f"""
CREATE OR REPLACE FUNCTION {FUNCTION}() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'audit: table en ajout seul' USING ERRCODE = 'integrity_constraint_violation';
END;
$$ LANGUAGE plpgsql;
CREATE TRIGGER {TABLE}_no_update BEFORE UPDATE ON {TABLE} FOR EACH ROW EXECUTE FUNCTION {FUNCTION}();
CREATE TRIGGER {TABLE}_no_delete BEFORE DELETE ON {TABLE} FOR EACH ROW EXECUTE FUNCTION {FUNCTION}();
CREATE TRIGGER {TABLE}_no_truncate BEFORE TRUNCATE ON {TABLE} FOR EACH STATEMENT EXECUTE FUNCTION {FUNCTION}();
"""

REMOVE = f"""
DROP TRIGGER IF EXISTS {TABLE}_no_update ON {TABLE};
DROP TRIGGER IF EXISTS {TABLE}_no_delete ON {TABLE};
DROP TRIGGER IF EXISTS {TABLE}_no_truncate ON {TABLE};
DROP FUNCTION IF EXISTS {FUNCTION}();
"""


def installer(apps, schema_editor):
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute(INSTALL)


def retirer(apps, schema_editor):
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute(REMOVE)


class Migration(migrations.Migration):
    dependencies = [("audit", "0003_alter_auditevent_action")]
    operations = [migrations.RunPython(installer, retirer)]
