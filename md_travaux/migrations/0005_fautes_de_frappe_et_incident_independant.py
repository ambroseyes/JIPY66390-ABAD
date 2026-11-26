"""Corrige `sinsitre` en `sinistre` et `desigantion` en `designation`, et rompt la dépendance circulaire sinistre <-> type d'incident.

Renommages sans perte de données. Le type d'incident devient un référentiel : sa clé vers un sinistre est facultative et vidée
si le sinistre disparaît (avant : la suppression d'un sinistre supprimait son type d'incident, donc tous les sinistres de ce
type). Un type d'incident utilisé par un sinistre ne peut plus être supprimé (RESTRICT).
"""
import django.db.models.deletion
from django.db import migrations, models

DESIGNATIONS = ("fiche_type_equipement", "fiche_photo_sinistre", "fiche_carnet_bord", "fiche_sinistre", "fiche_photo")
CLES_SINISTRE = (("fiche_photo_sinistre", "sinistre_photo_infos"), ("fiche_carnet_bord", "sinistre_carnet_infos"))


class Migration(migrations.Migration):

    dependencies = [
        ('md_travaux', '0004_restriction_des_suppressions'),
    ]

    operations = [
        *[migrations.RenameField(model_name=modele, old_name='desigantion', new_name='designation') for modele in DESIGNATIONS],
        *[migrations.RenameField(model_name=modele, old_name='sinsitre', new_name='sinistre')
          for modele in ("fiche_photo_sinistre", "fiche_carnet_bord", "fiche_type_incident")],
        *[migrations.AlterField(
            model_name=modele, name='sinistre',
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name=related, to='md_travaux.fiche_sinistre'),
        ) for modele, related in CLES_SINISTRE],
        migrations.AlterField(
            model_name='fiche_type_incident', name='sinistre',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                                    related_name='sinistre_incident_infos', to='md_travaux.fiche_sinistre'),
        ),
        migrations.AlterField(
            model_name='fiche_sinistre', name='type_incident',
            field=models.ForeignKey(on_delete=django.db.models.deletion.RESTRICT, to='md_travaux.fiche_type_incident'),
        ),
    ]
