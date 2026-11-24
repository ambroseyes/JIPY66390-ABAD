from django.db import models
from django.contrib.auth.models import User
from accounts.models import Module

from md_locative.models import FICHE_PROPRIETAIRE_locat


class FICHE_COMPTE_COMPTABLE(models.Model):
    classe_comptable = models.ForeignKey(
        'FICHE_CLASSE_COMPTABLE', on_delete=models.CASCADE)
    code = models.PositiveIntegerField(
        "Code",
        db_index=True,
        unique=True,
        error_messages= {'unique':'Code déjà utilisé'}
    )
    designation = models.CharField(
        "Désignation", 
        max_length=200, 
        db_index=True,
        unique=True,
        error_messages= {'unique':'Cette désignation existe déjà'}
    )

    def __str__(self):
        return f"Compte {self.code} {self.designation}"


class FICHE_CLASSE_COMPTABLE(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE,
                             verbose_name="Autheur", db_index=True)
    designation = models.CharField(
        "Désignation", 
        max_length=200, 
        db_index=True,
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['user', 'designation'], name='fiche_classe_comptable_designation_unique_par_compte'),
        ]

    def __str__(self):
        return f"{self.designation}"


class FICHE_TYPE_COMPTABILITE(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE,
                             verbose_name="Autheur", db_index=True)
    designation = models.CharField(
        "Désignation", 
        max_length=200, 
        db_index=True,
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['user', 'designation'], name='fiche_type_comptabilite_designation_unique_par_compte'),
        ]

    def __str__(self):
        return f"Type de comptabilité --- {self.designation}"


class FICHE_JOURNAL_COMPTABLE(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE,
                             verbose_name="Autheur", db_index=True)
    code = models.PositiveIntegerField(
        "Code",
        db_index=True,
    )
    designation = models.CharField(
        "Désignation", 
        max_length=200, 
        db_index=True,
    )
    

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['user', 'code'], name='fiche_journal_comptable_code_unique_par_compte'),
            models.UniqueConstraint(fields=['user', 'designation'], name='fiche_journal_comptable_designation_unique_par_compte'),
        ]

    def __str__(self):
        return f"journal : {self.designation}"


class FICHE_PAIEMENT_CARTE_BANCAIRE(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE,
                             verbose_name="Autheur", db_index=True)
    cle_public = models.CharField("Clé public", max_length=200,
                                  db_index=True)
    cle_privee = models.CharField("Clé privée", max_length=200,
                                  db_index=True)

    def __str__(self):
        return f"carte bancaire de clé public : {self.cle_public}"



class OPERATION_DIVERSE(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE,
                             verbose_name="Autheur", db_index=True)
    compte_cptable = models.ForeignKey(FICHE_COMPTE_COMPTABLE, 
                        on_delete=models.CASCADE, 
                        verbose_name="Opération diverse", 
                        db_index=True)
    proprio = models.ForeignKey(FICHE_PROPRIETAIRE_locat, 
                        on_delete=models.CASCADE, 
                        verbose_name="Propriétaire", 
                        db_index=True)

    module = models.ForeignKey(Module, 
                        on_delete=models.CASCADE, 
                        verbose_name="Module", 
                        db_index=True, null=True, 
                        blank=True)
    journal = models.ForeignKey(FICHE_JOURNAL_COMPTABLE, 
                        on_delete=models.CASCADE, 
                        verbose_name="Journal", 
                        db_index=True, null=True, 
                        blank=True)

    ref_piece = models.CharField("Réf pièce", 
                                max_length=200, 
                                null=True, blank=True)
    libelle = models.CharField("Libellé", max_length=200)
    debit = models.CharField("Débit", 
                        max_length=200, 
                        null=True, blank=True)
    credit = models.CharField("Crédit", 
                        max_length=200, 
                        null=True, blank=True)
    date_op = models.DateField("Date de l'opération", auto_now=False, auto_now_add=False)


    def __str__(self):
        return f"OD--{self.libelle}"