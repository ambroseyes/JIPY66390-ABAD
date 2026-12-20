"""D-IAM-8 : rejoue la reprise des référentiels avec la règle d'éclatement (une copie par agence citante) sur une base où 0013 et 0014 ont déjà tourné avec l'ancienne règle.
Rejouable : sans effet sur une base déjà résolue. Retour arrière sans effet."""
from django.db import migrations

from core.rattachement import reprise_de_tous_les_referentiels


class Migration(migrations.Migration):
    dependencies = [("core", "0014_reprise_des_referentiels_des_travaux")]

    operations = [migrations.RunPython(reprise_de_tous_les_referentiels, migrations.RunPython.noop)]
