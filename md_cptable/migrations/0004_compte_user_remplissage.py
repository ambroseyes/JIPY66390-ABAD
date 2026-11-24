"""Remplit le propriétaire des comptes comptables existants à partir de leur classe (étape de données).

Séparée du schéma : sur PostgreSQL, modifier une table qui a des événements de contrainte en attente dans la même
transaction échoue. Rejouable (ne touche que les comptes sans propriétaire) ; la marche arrière n'a rien à défaire.
"""
from django.db import migrations


def remplir_le_proprietaire(apps, schema_editor):
    compte_model = apps.get_model("md_cptable", "FICHE_COMPTE_COMPTABLE")
    for compte in compte_model.objects.filter(user__isnull=True).select_related("classe_comptable"):
        compte.user_id = compte.classe_comptable.user_id
        compte.save(update_fields=["user"])


class Migration(migrations.Migration):
    dependencies = [("md_cptable", "0003_compte_user_nullable")]
    operations = [migrations.RunPython(remplir_le_proprietaire, migrations.RunPython.noop)]
