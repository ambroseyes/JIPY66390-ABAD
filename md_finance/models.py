from decimal import Decimal

from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator, MaxValueValidator


from md_cptable.models import FICHE_COMPTE_COMPTABLE
from md_locative.models import FICHE_BIEN_LOCATIVE_locat, FICHE_IMMEUBLE_locat, FICHE_PROPRIETAIRE_locat
from md_syndic.models import FICHE_COPROPRIETE
from core.models import RattacheAUneAgence
from md_finance.lecture_duree import DUREE_MAXIMUM_EN_MOIS, DUREE_MINIMUM_EN_MOIS

# Plus grand entier que la base stocke dans une colonne entière (4 octets) : au-delà, PostgreSQL répond par une erreur.
ENTIER_MAX_EN_BASE = 2**31 - 1
# Un montant d'échéance n'est jamais négatif ; zéro est permis (dernier capital restant, assurance absente).
MONTANT_POSITIF_OU_NUL = MinValueValidator(Decimal("0"))
MONTANT_DU_PRET_MINIMUM = MinValueValidator(Decimal("0.01"))




class FICHE_PRET_IMMOBILIER(RattacheAUneAgence):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
    #============================= COMPTABILITÉ ===========================================================================
    cpt_comptable_capital = models.ForeignKey(FICHE_COMPTE_COMPTABLE, 
        on_delete=models.RESTRICT, 
        related_name='fiches_pret_immo_cap', 
        verbose_name="Compte comptable capital",
        null=True, blank=True)
        
    cpt_comptable_interet = models.ForeignKey(FICHE_COMPTE_COMPTABLE, 
        on_delete=models.RESTRICT,
        related_name='fiches_pret_immo_inter',
        verbose_name="Compte comptable intérêts",
        null=True, blank=True)

    cpt_comptable_frais = models.ForeignKey(FICHE_COMPTE_COMPTABLE, 
        on_delete=models.RESTRICT,
        related_name='fiches_pret_immo_frais', 
        verbose_name="Compte comptable frais",
        null=True, blank=True)

    cpt_comptable_assur_empr = models.ForeignKey(FICHE_COMPTE_COMPTABLE, 
        on_delete=models.RESTRICT,
        related_name='fiches_pret_immo_empr', 
        verbose_name="Compte comptable assurance emprunteur",
        null=True, blank=True)

    #============================= BIEN LIÉ AU FINANCE ======================================================================
    bien = models.ForeignKey(FICHE_BIEN_LOCATIVE_locat, on_delete=models.CASCADE,
        related_name='fiches_pret_immo_bien',
        null=True, blank=True)

    immeuble = models.ForeignKey(FICHE_IMMEUBLE_locat, on_delete=models.CASCADE,
        related_name='fiches_pret_immo_immeub',
        null=True, blank=True)

    copropriete = models.ForeignKey(FICHE_COPROPRIETE, on_delete=models.CASCADE,
        related_name='fiches_pret_immo_copro',
        null=True, blank=True)

    user = models.ForeignKey(User, on_delete=models.CASCADE, 
            verbose_name="Autheur", db_index=True)

    proprio = models.ForeignKey(FICHE_PROPRIETAIRE_locat, on_delete=models.CASCADE, 
        verbose_name="Propriétaire")
    code = models.CharField("Code", max_length=200)
    designation = models.CharField("Désignation", max_length=200)
    montant = models.DecimalField("Montant", max_digits=10, decimal_places=2, validators=[MONTANT_DU_PRET_MINIMUM])
    date_pret = models.DateField("Date du pret", auto_now=False, auto_now_add=False)
    taux_interet = models.DecimalField("Taux d'intérêt (en %)", max_digits=6, decimal_places=3,
        validators=[MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("100"))],
        help_text="en pourcentage, de 0 à 100, trois décimales au plus : 2,5")
    duree_pret = models.PositiveSmallIntegerField(
        "Durée du prêt (en mois)",
        validators=[MinValueValidator(DUREE_MINIMUM_EN_MOIS), MaxValueValidator(DUREE_MAXIMUM_EN_MOIS)],
        help_text="en mois, de 1 à 600 ; « 5ans » est converti en 60 mois")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['user', 'code'], name='fiche_pret_immobilier_code_unique_par_compte'),
            models.CheckConstraint(condition=models.Q(taux_interet__gte=0, taux_interet__lte=100),
                                   name='fiche_pret_immobilier_taux_entre_0_et_100'),
            models.CheckConstraint(condition=models.Q(duree_pret__gte=DUREE_MINIMUM_EN_MOIS, duree_pret__lte=DUREE_MAXIMUM_EN_MOIS),
                                   name='fiche_pret_immobilier_duree_entre_1_et_600_mois'),
            models.UniqueConstraint(fields=['user', 'designation'], name='fiche_pret_immobilier_designation_unique_par_compte'),
        ]

    def __str__(self):
        return f"Fiche pret {self.code}--{self.designation}"
 



class FICHE_ECHEANCE(models.Model):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
    pret_immo = models.ForeignKey(
        FICHE_PRET_IMMOBILIER, 
        on_delete=models.CASCADE, 
        related_name="echeances",
        verbose_name="Pret immobilier",
    )
    numero_echeance = models.IntegerField(
        "Numéro écheance", validators=[
        MinValueValidator(0),
        MaxValueValidator(ENTIER_MAX_EN_BASE)
    ])
    date_echeance = models.DateField("Date d'écheance", 
                                    auto_now=False, 
                                    auto_now_add=False)
    capital = models.DecimalField("Capital", 
        max_digits=10, decimal_places=3, validators=[MONTANT_POSITIF_OU_NUL])
    interet = models.DecimalField("Intéret", 
        max_digits=10, decimal_places=3, validators=[MONTANT_POSITIF_OU_NUL])
    assurance = models.DecimalField("Assurance", 
        max_digits=10, decimal_places=3, validators=[MONTANT_POSITIF_OU_NUL])
    echeance = models.DecimalField("Écheance", 
        max_digits=10, decimal_places=3, validators=[MONTANT_POSITIF_OU_NUL])
    capital_restant = models.DecimalField("Capital restant", 
        max_digits=10, decimal_places=3, validators=[MONTANT_POSITIF_OU_NUL])
    is_regle = models.BooleanField("Échéance réglée ?", default=False)

    class Meta:
        constraints = [
            # Le numéro d'une échéance est propre à son prêt : le n° 1 existe dans chaque prêt.
            models.UniqueConstraint(fields=['pret_immo', 'numero_echeance'], name='echeance_numero_unique_par_pret'),
        ]

    def __str__(self):
        return f"Numéro d'écheance {self.numero_echeance}"
 




