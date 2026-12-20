"""D-IAM-8 : rattache les types de travaux et les lieux à l'agence qui les cite (une seule, nom non déjà pris). Les cas ambigus ou inutilisés restent sans agence. Retour arrière sans effet."""
from django.db import migrations

from core.rattachement import reprise_des_referentiels_des_travaux


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0013_reprise_des_referentiels"),
        ("md_locative", "0012_referentiels_de_l_agence_suite"),
        ("md_travaux", "0008_referentiels_de_l_agence_suite"),
        ("md_GED", "0007_agence_de_la_fiche"),
        ("md_conformite", "0005_agence_de_la_fiche"),
        ("md_cptable", "0010_agence_de_la_fiche"),
        ("md_etat_lieu", "0002_agence_de_la_fiche"),
        ("md_extranet", "0004_agence_de_la_fiche"),
        ("md_finance", "0007_agence_de_la_fiche"),
        ("md_reg", "0006_agence_de_la_fiche"),
    ]

    operations = [migrations.RunPython(reprise_des_referentiels_des_travaux, migrations.RunPython.noop)]
