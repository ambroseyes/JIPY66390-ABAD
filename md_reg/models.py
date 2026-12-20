from decimal import Decimal

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.contrib.auth.models import User
from md_locative.models import (TYPE_BAIL, FICHE_PROPRIETAIRE_locat)
from core.models import RattacheAUneAgence

TAUX = dict(max_digits=6, decimal_places=3, null=True, blank=True, db_index=True,
            validators=[MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("100"))])
HONORAIRE = dict(max_digits=12, decimal_places=2, null=True, blank=True, db_index=True,
                 validators=[MinValueValidator(Decimal("0"))])




class FICHE_PROJET_MANDAT(RattacheAUneAgence):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
    numero_projet_mandat = models.CharField(
        "Numéro du projet de mandat", 
        max_length=200, 
        db_index=True,
        help_text="Le numéro doit être unique dans votre registre"
    ) 
    user = models.ForeignKey(User, on_delete=models.CASCADE, 
            verbose_name="Autheur", db_index=True)

    proprio_mandat = models.ForeignKey(
        FICHE_PROPRIETAIRE_locat, 
        on_delete=models.CASCADE, 
        verbose_name="Propriétaire/mandant",
        help_text="Choisir un propriétaire/mandant"
    )
            
    adress_mandat = models.TextField(
        "Adresse du propriétaire / mandant",
        null=True,
        blank=True,
        help_text="Adresse du propriétaire/mandant"
    )
    
    date_deb = models.DateField("Date de début", auto_now=False, auto_now_add=False)
    date_fin = models.DateField("Date de fin", auto_now=False, auto_now_add=False)
    observations = models.TextField("Observations", null=True, blank=True)

    is_mandat = models.BooleanField(
        "Est un mandat ?", 
        default=False, 
        null=True, 
        blank=True, 
        help_text="Est un mandat ?"
    )
    
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "numero_projet_mandat"], name="mandat_numero_unique_par_compte"),
        ]

    def __str__(self):
        if self.is_mandat:
            return f"Mandat de N° {self.numero_projet_mandat}-{self.id}"
        else:
            return f"Projet mandat de N° {self.numero_projet_mandat}-{self.id}"




class FICHE_AUTRE_INFOS(models.Model):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
    #====================clés étrangères=========================================================
    projet_mandat = models.OneToOneField(
        FICHE_PROJET_MANDAT, 
        on_delete=models.CASCADE, 
        verbose_name="Projet de mandat concerné",
        related_name="fiche_autre_infos"
    )
    #============================================================================================
    depot_garantie_conserv = models.BooleanField(
        "Dépot de garantie",
        default=False, 
        null=True, 
        blank=True, 
        db_index=True
    )
    provision_charge = models.BooleanField("Povision pour charge",
            default=False, null=True, blank=True, db_index=True)
    type_bail = models.ForeignKey(TYPE_BAIL, 
            on_delete=models.CASCADE, 
            verbose_name="Type de bail concerné",
            null=True, blank=True, db_index=True)
    mandataire_rech_loc = models.BooleanField(
        "Mandataire de recherche locataire",
        default=False, null=True, blank=True, db_index=True)
    taux_ht = models.DecimalField("Taux HT (en %)", **TAUX)
    base_calcul = models.CharField("Base de calcul", 
        max_length=50, null=True, blank=True, db_index=True)
    taux_tva = models.DecimalField("Taux TVA (en %)", **TAUX)
    honoraire_ht_rech_locat = models.DecimalField("Honoraire de recherche du locataire (en €)", **HONORAIRE)
    honoraire_ht_etat_lieu = models.DecimalField("Honoraire HT état des lieux (en €)", **HONORAIRE)
    superficie = models.CharField("Superficie", max_length=50, 
                null=True, blank=True, db_index=True)
    zone = models.CharField("Zone", max_length=50, 
                null=True, blank=True, db_index=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(taux_ht__isnull=True) | models.Q(taux_ht__gte=0, taux_ht__lte=100),
                                   name="autre_infos_taux_ht_entre_0_et_100"),
            models.CheckConstraint(condition=models.Q(taux_tva__isnull=True) | models.Q(taux_tva__gte=0, taux_tva__lte=100),
                                   name="autre_infos_taux_tva_entre_0_et_100"),
            models.CheckConstraint(condition=models.Q(honoraire_ht_rech_locat__isnull=True) | models.Q(honoraire_ht_rech_locat__gte=0),
                                   name="autre_infos_honoraire_recherche_positif"),
            models.CheckConstraint(condition=models.Q(honoraire_ht_etat_lieu__isnull=True) | models.Q(honoraire_ht_etat_lieu__gte=0),
                                   name="autre_infos_honoraire_etat_lieux_positif"),
        ]

    def __str__(self):
        return "Infos supplémentaire du mandat {0}".format(
            self.projet_mandat.numero_projet_mandat
        )



