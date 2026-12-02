"""D2 : montant d'un ordre de service : de l'entier (sans centimes) au décimal à deux décimales, positif ou nul, avec contrainte en base.

La conversion entier -> décimal ne perd rien. La migration REFUSE de s'appliquer s'il existe un montant négatif (identifiants donnés, jamais les
valeurs ; rien n'est modifié). Une seule transaction. Retour arrière : contrainte retirée, colonne de nouveau entière (les centimes éventuels
saisis depuis sont arrondis : à connaître avant de revenir en arrière).
"""
from decimal import Decimal

import django.core.validators
from django.db import migrations, models

from core.lecture_valeurs import Colonne, controler_et_normaliser_colonnes, lire_montant_positif_ou_nul

COLONNES = (Colonne("montant_os", lire_montant_positif_ou_nul, obligatoire=True),)


def verifier(apps, schema_editor):
    controler_et_normaliser_colonnes(apps, schema_editor, "md_travaux", "FICHE_ORDRE_SERVICE", COLONNES, "md_travaux.0006", reecrire=False)


def ne_rien_faire(apps, schema_editor):
    """Retour arrière : rien à défaire en plus du changement de type."""


class Migration(migrations.Migration):

    dependencies = [
        ('md_travaux', '0005_fautes_de_frappe_et_incident_independant'),
    ]

    operations = [
        migrations.RunPython(verifier, ne_rien_faire),
        migrations.AlterField(
            model_name='fiche_ordre_service',
            name='montant_os',
            field=models.DecimalField(db_index=True, decimal_places=2, max_digits=12,
                                      validators=[django.core.validators.MinValueValidator(Decimal('0'))], verbose_name='Montant OS'),
        ),
        migrations.AddConstraint(
            model_name='fiche_ordre_service',
            constraint=models.CheckConstraint(condition=models.Q(montant_os__gte=0), name='ordre_service_montant_positif_ou_nul'),
        ),
    ]
