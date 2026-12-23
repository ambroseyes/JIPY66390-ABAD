"""D2 (suite), 2/2 : durée d'un prêt : bascule vers la colonne en mois (suppression du texte, colonne obligatoire, bornes en base).

Suppose 0008 appliquée : toutes les durées y ont été copiées (sinon 0008 a refusé). Retour arrière : l'ancienne colonne texte est recréée vide,
puis remplie par le retour arrière de 0008 (« N mois »).
"""
import django.core.validators
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('md_finance', '0008_duree_pret_en_mois_copie'),
    ]

    operations = [
        # La colonne texte devient facultative avant d'être supprimée : au retour arrière, elle est recréée sans valeur, sans erreur.
        migrations.AlterField(
            model_name='fiche_pret_immobilier',
            name='duree_pret',
            field=models.CharField(blank=True, default='', help_text='exemple: 12jr, 02mois, 5ans, etc...', max_length=20, verbose_name='Durée du pret'),
        ),
        migrations.RemoveField(model_name='fiche_pret_immobilier', name='duree_pret'),
        migrations.RenameField(model_name='fiche_pret_immobilier', old_name='duree_pret_mois', new_name='duree_pret'),
        migrations.AlterField(
            model_name='fiche_pret_immobilier',
            name='duree_pret',
            field=models.PositiveSmallIntegerField(
                help_text='en mois, de 1 à 600 ; « 5ans » est converti en 60 mois',
                validators=[django.core.validators.MinValueValidator(1), django.core.validators.MaxValueValidator(600)],
                verbose_name='Durée du prêt (en mois)'),
        ),
        migrations.AddConstraint(
            model_name='fiche_pret_immobilier',
            constraint=models.CheckConstraint(condition=models.Q(duree_pret__gte=1, duree_pret__lte=600),
                                              name='fiche_pret_immobilier_duree_entre_1_et_600_mois'),
        ),
    ]
