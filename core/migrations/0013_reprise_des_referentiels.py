"""B : rattache les biens et types de bail à l'agence qui les cite (une seule). Les cas ambigus ou inutilisés restent sans agence. Retour arrière sans effet."""
from django.db import migrations

from core.rattachement import reprise_des_referentiels_de_b


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0011_reprise_agence_des_fiches"),      # d'où viennent les colonnes d'agence de toutes les fiches citantes
        ("core", "0012_plusieurs_agences_par_compte"),
        ("md_locative", "0011_referentiels_de_l_agence"),
    ]

    operations = [migrations.RunPython(reprise_des_referentiels_de_b, migrations.RunPython.noop)]
