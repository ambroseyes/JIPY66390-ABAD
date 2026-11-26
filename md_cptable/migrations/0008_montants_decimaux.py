"""D1 : débit et crédit des opérations diverses : du texte libre au décimal, avec contrainte en base.

Ordre : (1) contrôle et normalisation des valeurs existantes, qui REFUSE de continuer s'il reste une valeur illisible, deux montants ou
aucun montant (rien n'est effacé, rien n'est deviné ; le message donne les identifiants, jamais les valeurs) ; (2) changement de type ;
(3) contrainte. Tout est dans une seule transaction : un refus laisse la base telle qu'elle était.
Retour arrière : la contrainte disparaît, les colonnes redeviennent du texte (mêmes valeurs, deux décimales).
"""
from decimal import Decimal

import django.core.validators
from django.db import migrations, models

from md_cptable.controle_montants import analyser, resume_des_anomalies


def verifier_et_normaliser(apps, schema_editor):
    modele = apps.get_model("md_cptable", "OPERATION_DIVERSE")
    base = schema_editor.connection.alias
    analyse = analyser(modele.objects.using(base).order_by("pk").values_list("pk", "debit", "credit"))
    if analyse.anomalies:
        raise RuntimeError(
            "Migration md_cptable.0008 refusée : des opérations diverses ne sont pas convertibles, rien n'a été modifié.\n"
            + resume_des_anomalies(analyse)
            + "\nCorriger ces opérations depuis l'application (commande de contrôle : controler_montants_operations), puis relancer.")
    for identifiant, (debit, credit) in analyse.convertis.items():
        modele.objects.using(base).filter(pk=identifiant).update(
            debit=None if debit is None else format(debit, "f"), credit=None if credit is None else format(credit, "f"))


def ne_rien_faire(apps, schema_editor):
    """Retour arrière : le changement de type reconvertit déjà les valeurs en texte ; rien d'autre à défaire."""


class Migration(migrations.Migration):

    dependencies = [
        ('md_cptable', '0007_protection_ecritures'),
    ]

    operations = [
        migrations.RunPython(verifier_et_normaliser, ne_rien_faire),
        migrations.AlterField(
            model_name='operation_diverse',
            name='debit',
            field=models.DecimalField(blank=True, decimal_places=2, max_digits=12, null=True,
                                      validators=[django.core.validators.MinValueValidator(Decimal('0.01'))], verbose_name='Débit'),
        ),
        migrations.AlterField(
            model_name='operation_diverse',
            name='credit',
            field=models.DecimalField(blank=True, decimal_places=2, max_digits=12, null=True,
                                      validators=[django.core.validators.MinValueValidator(Decimal('0.01'))], verbose_name='Crédit'),
        ),
        migrations.AddConstraint(
            model_name='operation_diverse',
            constraint=models.CheckConstraint(
                condition=(models.Q(debit__isnull=False, credit__isnull=True, debit__gt=0)
                           | models.Q(debit__isnull=True, credit__isnull=False, credit__gt=0)),
                name='operation_diverse_un_seul_montant_positif'),
        ),
    ]
