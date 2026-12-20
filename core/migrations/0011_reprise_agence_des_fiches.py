"""IAM-3 (C1) : rattache les fiches existantes à l'agence de leur auteur, une fois toutes les colonnes `organisation` créées. Rejouable ; retour arrière sans effet."""
from django.db import migrations

from core.rattachement import reprise_de_migration


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0010_role_agence_du_membre"),
        ("md_GED", "0007_agence_de_la_fiche"),
        ("md_conformite", "0005_agence_de_la_fiche"),
        ("md_cptable", "0010_agence_de_la_fiche"),
        ("md_etat_lieu", "0002_agence_de_la_fiche"),
        ("md_extranet", "0004_agence_de_la_fiche"),
        ("md_finance", "0007_agence_de_la_fiche"),
        ("md_locative", "0010_agence_de_la_fiche"),
        ("md_reg", "0006_agence_de_la_fiche"),
        ("md_travaux", "0007_agence_de_la_fiche"),
    ]

    operations = [migrations.RunPython(reprise_de_migration, migrations.RunPython.noop)]
