from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models
from django.contrib.auth.models import User
from accounts.models import Module

from md_locative.models import FICHE_PROPRIETAIRE_locat

MONTANT_MINIMUM = Decimal("0.01")   # un centime : un montant nul n'est pas une opération


class FICHE_COMPTE_COMPTABLE(models.Model):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
    classe_comptable = models.ForeignKey(
        'FICHE_CLASSE_COMPTABLE', on_delete=models.RESTRICT)
    # Rattachement direct à l'agence, recopié de la classe (voir save) : permet de contraindre le code et la
    # désignation « par agence » en base, ce qu'une clé étrangère indirecte ne permet pas.
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, editable=False, db_index=True,
        verbose_name="Propriétaire (suit la classe)", related_name="comptes_comptables")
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
            models.UniqueConstraint(fields=['user', 'code'], name='fiche_compte_comptable_code_unique_par_compte'),
            models.UniqueConstraint(fields=['user', 'designation'], name='fiche_compte_comptable_designation_unique_par_compte'),
        ]

    def save(self, *args, **kwargs):
        # Le propriétaire suit toujours la classe : il ne peut pas être forcé (cohérence avec la portée d'accès).
        self.user_id = self.classe_comptable.user_id
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Compte {self.code} {self.designation}"


class FICHE_CLASSE_COMPTABLE(models.Model):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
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


class FICHE_TYPE_COMPTABILITE(models.Model):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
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


class FICHE_JOURNAL_COMPTABLE(models.Model):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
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


class FICHE_PAIEMENT_CARTE_BANCAIRE(models.Model):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
    user = models.ForeignKey(User, on_delete=models.CASCADE,
                             verbose_name="Autheur", db_index=True)
    cle_public = models.CharField("Clé public", max_length=200,
                                  db_index=True)
    # Secret : jamais indexé, jamais affiché (liste, formulaire, administration). Reste stocké en clair en base :
    # la retirer ou la chiffrer est la décision D8 (aucun code ne l'utilise aujourd'hui).
    cle_privee = models.CharField("Clé privée", max_length=200)

    def __str__(self):
        return f"carte bancaire de clé public : {self.cle_public}"



class OPERATION_DIVERSE(models.Model):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
    user = models.ForeignKey(User, on_delete=models.CASCADE,
                             verbose_name="Autheur", db_index=True)
    compte_cptable = models.ForeignKey(FICHE_COMPTE_COMPTABLE, 
                        on_delete=models.RESTRICT, 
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
                        on_delete=models.RESTRICT, 
                        verbose_name="Journal", 
                        db_index=True, null=True, 
                        blank=True)

    ref_piece = models.CharField("Réf pièce", 
                                max_length=200, 
                                null=True, blank=True)
    libelle = models.CharField("Libellé", max_length=200)
    debit = models.DecimalField("Débit", max_digits=12, decimal_places=2,
                        validators=[MinValueValidator(MONTANT_MINIMUM)],
                        null=True, blank=True)
    credit = models.DecimalField("Crédit", max_digits=12, decimal_places=2,
                        validators=[MinValueValidator(MONTANT_MINIMUM)],
                        null=True, blank=True)
    date_op = models.DateField("Date de l'opération", auto_now=False, auto_now_add=False)

    class Meta:
        constraints = [
            # Un montant au débit OU au crédit, jamais les deux, jamais aucun, strictement positif : la base le garantit,
            # pas seulement le formulaire.
            models.CheckConstraint(
                condition=(models.Q(debit__isnull=False, credit__isnull=True, debit__gt=0)
                           | models.Q(debit__isnull=True, credit__isnull=False, credit__gt=0)),
                name="operation_diverse_un_seul_montant_positif"),
        ]


    def __str__(self):
        return f"OD--{self.libelle}"