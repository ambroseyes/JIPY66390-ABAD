"""D2 : taux et honoraires d'un mandat : du texte libre au décimal, avec contraintes en base.

Taux : de 0 à 100 (trois décimales). Honoraires : montants en euros, positifs ou nuls (deux décimales). Les valeurs vides deviennent NULL.
La migration REFUSE de s'appliquer s'il reste une valeur illisible, hors des bornes ou négative (rien n'est effacé ni deviné ; identifiants,
colonnes et motifs donnés, jamais les valeurs). Une seule transaction. Retour arrière : contraintes retirées, colonnes en texte.
"""
from decimal import Decimal

import django.core.validators
from django.db import migrations, models

from core.lecture_valeurs import Colonne, controler_et_normaliser_colonnes, lire_montant_positif_ou_nul, lire_taux

COLONNES = (Colonne("taux_ht", lire_taux), Colonne("taux_tva", lire_taux),
            Colonne("honoraire_ht_rech_locat", lire_montant_positif_ou_nul), Colonne("honoraire_ht_etat_lieu", lire_montant_positif_ou_nul))
TAUX = dict(max_digits=6, decimal_places=3, null=True, blank=True, db_index=True,
            validators=[django.core.validators.MinValueValidator(Decimal('0')), django.core.validators.MaxValueValidator(Decimal('100'))])
HONORAIRE = dict(max_digits=12, decimal_places=2, null=True, blank=True, db_index=True,
                 validators=[django.core.validators.MinValueValidator(Decimal('0'))])


def verifier_et_normaliser(apps, schema_editor):
    controler_et_normaliser_colonnes(apps, schema_editor, "md_reg", "FICHE_AUTRE_INFOS", COLONNES, "md_reg.0005")


def ne_rien_faire(apps, schema_editor):
    """Retour arrière : le changement de type reconvertit déjà les valeurs en texte."""


class Migration(migrations.Migration):

    dependencies = [
        ('md_reg', '0004_numero_unique_par_compte'),
    ]

    operations = [
        migrations.RunPython(verifier_et_normaliser, ne_rien_faire),
        migrations.AlterField(model_name='fiche_autre_infos', name='taux_ht', field=models.DecimalField(verbose_name='Taux HT (en %)', **TAUX)),
        migrations.AlterField(model_name='fiche_autre_infos', name='taux_tva', field=models.DecimalField(verbose_name='Taux TVA (en %)', **TAUX)),
        migrations.AlterField(model_name='fiche_autre_infos', name='honoraire_ht_rech_locat',
                              field=models.DecimalField(verbose_name='Honoraire de recherche du locataire (en €)', **HONORAIRE)),
        migrations.AlterField(model_name='fiche_autre_infos', name='honoraire_ht_etat_lieu',
                              field=models.DecimalField(verbose_name='Honoraire HT état des lieux (en €)', **HONORAIRE)),
        migrations.AddConstraint(model_name='fiche_autre_infos', constraint=models.CheckConstraint(
            condition=models.Q(taux_ht__isnull=True) | models.Q(taux_ht__gte=0, taux_ht__lte=100), name='autre_infos_taux_ht_entre_0_et_100')),
        migrations.AddConstraint(model_name='fiche_autre_infos', constraint=models.CheckConstraint(
            condition=models.Q(taux_tva__isnull=True) | models.Q(taux_tva__gte=0, taux_tva__lte=100), name='autre_infos_taux_tva_entre_0_et_100')),
        migrations.AddConstraint(model_name='fiche_autre_infos', constraint=models.CheckConstraint(
            condition=models.Q(honoraire_ht_rech_locat__isnull=True) | models.Q(honoraire_ht_rech_locat__gte=0),
            name='autre_infos_honoraire_recherche_positif')),
        migrations.AddConstraint(model_name='fiche_autre_infos', constraint=models.CheckConstraint(
            condition=models.Q(honoraire_ht_etat_lieu__isnull=True) | models.Q(honoraire_ht_etat_lieu__gte=0),
            name='autre_infos_honoraire_etat_lieux_positif')),
    ]
