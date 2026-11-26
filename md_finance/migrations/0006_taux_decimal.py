"""D2 : taux d'intérêt d'un prêt : du texte libre (« 12%, 1.123% ») au décimal de 0 à 100, avec contrainte en base.

(1) contrôle des valeurs existantes : la migration REFUSE de s'appliquer s'il reste une valeur illisible, hors des bornes ou absente (rien n'est
effacé ni deviné ; identifiants et motifs donnés, jamais les valeurs) ; (2) changement de type ; (3) contrainte. Une seule transaction.
Retour arrière : la contrainte disparaît, la colonne redevient du texte (mêmes valeurs, trois décimales).
"""
from decimal import Decimal

import django.core.validators
from django.db import migrations, models

from core.lecture_valeurs import Colonne, controler_et_normaliser_colonnes, lire_taux

COLONNES = (Colonne("taux_interet", lire_taux, obligatoire=True),)


def verifier_et_normaliser(apps, schema_editor):
    controler_et_normaliser_colonnes(apps, schema_editor, "md_finance", "FICHE_PRET_IMMOBILIER", COLONNES, "md_finance.0006")


def ne_rien_faire(apps, schema_editor):
    """Retour arrière : le changement de type reconvertit déjà les valeurs en texte."""


class Migration(migrations.Migration):

    dependencies = [
        ('md_finance', '0005_montants_decimaux_bornes'),
    ]

    operations = [
        migrations.RunPython(verifier_et_normaliser, ne_rien_faire),
        migrations.AlterField(
            model_name='fiche_pret_immobilier',
            name='taux_interet',
            field=models.DecimalField(decimal_places=3, help_text='en pourcentage, de 0 à 100, trois décimales au plus : 2,5', max_digits=6,
                                      validators=[django.core.validators.MinValueValidator(Decimal('0')),
                                                  django.core.validators.MaxValueValidator(Decimal('100'))],
                                      verbose_name="Taux d'intérêt (en %)"),
        ),
        migrations.AddConstraint(
            model_name='fiche_pret_immobilier',
            constraint=models.CheckConstraint(condition=models.Q(taux_interet__gte=0, taux_interet__lte=100),
                                              name='fiche_pret_immobilier_taux_entre_0_et_100'),
        ),
    ]
