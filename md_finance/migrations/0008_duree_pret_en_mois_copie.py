"""D2 (suite), 1/2 : durée d'un prêt, du texte libre (« 12mois, 5ans ») au nombre de mois : ajout d'une colonne et copie des valeurs.

La colonne texte n'est PAS touchée ici. La copie REFUSE de s'appliquer s'il reste une durée qui n'est pas convertible (jours, texte illisible,
hors de 1 à 600 mois, vide) : rien n'est modifié, aucune valeur n'est tronquée ni devinée ; identifiants et motifs donnés, jamais les valeurs.
Retour arrière : la colonne texte reçoit « N mois » (l'unité d'origine, par exemple « 5ans », devient « 60 mois » : mêmes durées, autre écriture).
La bascule (suppression de l'ancienne colonne, contrainte) est dans la migration suivante.
"""
from django.db import migrations, models

from core.lecture_valeurs import Colonne, analyser, resume_des_anomalies
from md_finance.lecture_duree import lire_duree_en_mois

COLONNES = (Colonne("duree_pret", lire_duree_en_mois),)


def copier_en_mois(apps, schema_editor):
    pret = apps.get_model("md_finance", "FICHE_PRET_IMMOBILIER")
    base = schema_editor.connection.alias
    analyse = analyser(pret.objects.using(base).order_by("pk").values_list("pk", "duree_pret"), COLONNES)
    if analyse.anomalies:
        raise RuntimeError("Migration md_finance.0008 refusée : des durées ne sont pas convertibles en mois entiers, rien n'a été modifié.\n"
                           + resume_des_anomalies(analyse)
                           + "\nCorriger ces prêts depuis l'application (durée en mois entiers, de 1 à 600), puis relancer.")
    for identifiant, lues in analyse.convertis.items():
        pret.objects.using(base).filter(pk=identifiant).update(duree_pret_mois=lues["duree_pret"])


def recopier_en_texte(apps, schema_editor):
    pret = apps.get_model("md_finance", "FICHE_PRET_IMMOBILIER")
    base = schema_editor.connection.alias
    for identifiant, mois in pret.objects.using(base).exclude(duree_pret_mois=None).values_list("pk", "duree_pret_mois"):
        pret.objects.using(base).filter(pk=identifiant).update(duree_pret=f"{mois} mois")


class Migration(migrations.Migration):

    dependencies = [
        ('md_finance', '0007_agence_de_la_fiche'),
    ]

    operations = [
        migrations.AddField(
            model_name='fiche_pret_immobilier',
            name='duree_pret_mois',
            field=models.PositiveSmallIntegerField(null=True, verbose_name='Durée du prêt (en mois)'),
        ),
        migrations.RunPython(copier_en_mois, recopier_en_texte),
    ]
