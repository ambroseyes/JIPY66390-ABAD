"""D2 (suite) : montants des devis (travaux et sinistre) et des « autres infos » : jamais négatifs, avec contrainte en base.

Contrôle d'abord : la migration REFUSE de s'appliquer s'il existe un montant négatif (modèle, colonne et identifiants donnés, jamais les valeurs ;
rien n'est modifié). Puis validateurs, retrait d'un `max_length` sans effet sur des décimaux, et contraintes. Le reste à payer garde son signe
(un trop-perçu est négatif). Les types ne changent pas : aucune donnée n'est réécrite. Retour arrière : contraintes retirées, rien d'autre.
"""
from decimal import Decimal

import django.core.validators
from django.db import migrations, models

MODELES_ET_COLONNES = {
    "FICHE_PROPOSITION_TRAVAUX": ("montant_ht", "tva", "montant_ttc"),
    "FICHE_PROPOSITION_SINISTRE": ("montant_ht", "tva", "montant_ttc"),
    "FICHE_AUTRE_INFOS": ("montant_ht", "tva", "montant_ttc", "acomptes"),
}
IDENTIFIANTS_AFFICHES = 20
POSITIF = [django.core.validators.MinValueValidator(Decimal('0'))]


def refuser_les_montants_negatifs(apps, schema_editor):
    base = schema_editor.connection.alias
    lignes = []
    for nom, colonnes in MODELES_ET_COLONNES.items():
        modele = apps.get_model("md_travaux", nom)
        for colonne in colonnes:
            identifiants = list(modele.objects.using(base).filter(**{f"{colonne}__lt": 0}).order_by("pk").values_list("pk", flat=True))
            if identifiants:
                montres = ", ".join(map(str, identifiants[:IDENTIFIANTS_AFFICHES]))
                lignes.append(f"- {nom}.{colonne} : montant négatif : {len(identifiants)} (identifiants : {montres}"
                              f"{', …' if len(identifiants) > IDENTIFIANTS_AFFICHES else ''})")
    if lignes:
        raise RuntimeError("Migration md_travaux.0009 refusée : des montants sont négatifs, rien n'a été modifié.\n" + "\n".join(lignes)
                           + "\nCorriger ces lignes depuis l'application (ou décider d'un avoir : voir la décision métier), puis relancer.")


def ne_rien_faire(apps, schema_editor):
    """Retour arrière : rien n'a été réécrit."""


def montant(verbose_name, **options):
    return models.DecimalField(decimal_places=2, max_digits=10, validators=POSITIF, verbose_name=verbose_name, **options)


def validateurs_des_montants():
    """HT et TVA des trois modèles, TTC des deux devis (obligatoires) ; le TTC et les acomptes des « autres infos » sont facultatifs (plus bas)."""
    champs = [(modele, nom, libelle) for modele in ('fiche_proposition_travaux', 'fiche_proposition_sinistre', 'fiche_autre_infos')
              for nom, libelle in (('montant_ht', 'Montant HT'), ('tva', 'TVA'))]
    champs += [(modele, 'montant_ttc', 'Montant TTC') for modele in ('fiche_proposition_travaux', 'fiche_proposition_sinistre')]
    return [migrations.AlterField(model_name=modele, name=nom, field=montant(libelle)) for modele, nom, libelle in champs]


class Migration(migrations.Migration):

    dependencies = [
        ('md_travaux', '0008_referentiels_de_l_agence_suite'),
    ]

    operations = [
        migrations.RunPython(refuser_les_montants_negatifs, ne_rien_faire),
        *validateurs_des_montants(),
        migrations.AlterField(model_name='fiche_autre_infos', name='montant_ttc', field=montant('Montant TTC', blank=True, null=True)),
        migrations.AlterField(model_name='fiche_autre_infos', name='acomptes', field=montant('Acomptes', blank=True, null=True)),
        migrations.AddConstraint(
            model_name='fiche_proposition_travaux',
            constraint=models.CheckConstraint(condition=models.Q(montant_ht__gte=0, tva__gte=0, montant_ttc__gte=0),
                                              name='fiche_proposition_travaux_montants_positifs_ou_nuls')),
        migrations.AddConstraint(
            model_name='fiche_proposition_sinistre',
            constraint=models.CheckConstraint(condition=models.Q(montant_ht__gte=0, tva__gte=0, montant_ttc__gte=0),
                                              name='fiche_proposition_sinistre_montants_positifs_ou_nuls')),
        migrations.AddConstraint(
            model_name='fiche_autre_infos',
            constraint=models.CheckConstraint(condition=models.Q(montant_ht__gte=0, tva__gte=0, montant_ttc__gte=0, acomptes__gte=0),
                                              name='fiche_autre_infos_montants_positifs_ou_nuls')),
    ]
