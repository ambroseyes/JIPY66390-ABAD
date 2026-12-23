"""SEC-04 : le droit « finance.consulter » est séparé du droit de lecture générale.

Les rôles système le portent (comportement inchangé). Les rôles d'agence existants le reçoivent aussi, pour ne pas retirer d'un coup l'accès financier
qu'ils avaient (décision à confirmer par le gérant : il peut ensuite créer un rôle sans ce droit). Réversible : le retour arrière le retire des rôles
d'agence et supprime la permission si plus aucun rôle ne la porte.
"""
from django.db import migrations

CODE = "finance.consulter"
LIBELLE = "Consulter, modifier et exporter les données financières (loyers, règlements, relances, comptabilité, prêts, trésorerie)"


def accorder(apps, schema_editor):
    Permission, RoleDefini = apps.get_model("core", "Permission"), apps.get_model("core", "RoleDefini")
    permission, _ = Permission.objects.get_or_create(code=CODE, defaults={"libelle": LIBELLE})
    for role in RoleDefini.objects.filter(organisation__isnull=False, systeme=False):
        role.permissions.add(permission)


def retirer(apps, schema_editor):
    Permission, RoleDefini = apps.get_model("core", "Permission"), apps.get_model("core", "RoleDefini")
    permission = Permission.objects.filter(code=CODE).first()
    if permission is None:
        return
    for role in RoleDefini.objects.filter(organisation__isnull=False, systeme=False):
        role.permissions.remove(permission)
    if not permission.roles.exists():
        permission.delete()


class Migration(migrations.Migration):
    dependencies = [("core", "0016_organisation_type_compte")]
    operations = [migrations.RunPython(accorder, retirer)]
