from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models
from django.contrib.auth.models import User
from accounts.models import Module
from core.immuable import ImmuabiliteError, ModeleImmuable

from md_locative.models import FICHE_PROPRIETAIRE_locat
from core.models import RattacheAUneAgence

MONTANT_MINIMUM = Decimal("0.01")   # un centime : un montant nul n'est pas une opération


class FICHE_COMPTE_COMPTABLE(RattacheAUneAgence):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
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


class FICHE_CLASSE_COMPTABLE(RattacheAUneAgence):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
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


class FICHE_TYPE_COMPTABILITE(RattacheAUneAgence):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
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


class FICHE_JOURNAL_COMPTABLE(RattacheAUneAgence):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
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


class FICHE_PAIEMENT_CARTE_BANCAIRE(RattacheAUneAgence):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
    user = models.ForeignKey(User, on_delete=models.CASCADE,
                             verbose_name="Autheur", db_index=True)
    cle_public = models.CharField("Clé public", max_length=200,
                                  db_index=True)
    # Secret : jamais indexé, jamais affiché (liste, formulaire, administration). Reste stocké en clair en base :
    # la retirer ou la chiffrer est la décision D8 (aucun code ne l'utilise aujourd'hui).
    cle_privee = models.CharField("Clé privée", max_length=200)

    def __str__(self):
        return f"carte bancaire de clé public : {self.cle_public}"



class OPERATION_DIVERSE(RattacheAUneAgence):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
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

# -- Grand livre en partie double (FIN-2) ------------------------------------------------------------------------------------------
# Les invariants techniques sont garantis ici et en base ; le plan comptable applicable reste à valider par un professionnel.
class EcritureRefuseeError(ImmuabiliteError):
    """Une écriture, une période ou une clôture refusée, avec son motif lisible (jamais une valeur de donnée personnelle)."""


class PeriodeComptable(RattacheAUneAgence):
    """Une période d'exercice d'une agence : on n'écrit que dans une période ouverte ; une période clôturée ne se rouvre pas (décision à prendre)."""
    OUVERTE, CLOTUREE = "ouverte", "cloturee"
    STATUTS = [(OUVERTE, "Ouverte"), (CLOTUREE, "Clôturée")]

    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name="periodes_comptables", editable=False, verbose_name="Ouverte par")
    debut = models.DateField("Début")
    fin = models.DateField("Fin")
    statut = models.CharField("Statut", max_length=10, choices=STATUTS, default=OUVERTE)
    cloturee_le = models.DateTimeField("Clôturée le", null=True, blank=True)
    cloturee_par = models.ForeignKey(User, on_delete=models.PROTECT, null=True, blank=True, related_name="+", verbose_name="Clôturée par")

    class Meta:
        ordering = ["debut"]
        constraints = [
            models.CheckConstraint(condition=models.Q(debut__lte=models.F("fin")), name="periode_comptable_debut_avant_fin"),
            models.CheckConstraint(condition=models.Q(statut__in=["ouverte", "cloturee"]), name="periode_comptable_statut_connu"),
            models.UniqueConstraint(fields=["user", "debut"], name="periode_comptable_debut_unique_par_compte"),
        ]

    def __str__(self):
        return f"période {self.debut} → {self.fin} ({self.get_statut_display()})"


class EcritureComptable(RattacheAUneAgence, ModeleImmuable):
    """L'en-tête immuable d'une écriture équilibrée ; une correction est une écriture d'extourne liée (une seule fois)."""
    erreur_immuabilite = EcritureRefuseeError

    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name="ecritures_comptables", editable=False, verbose_name="Compte auquel appartient la fiche")
    journal = models.ForeignKey(FICHE_JOURNAL_COMPTABLE, on_delete=models.PROTECT, related_name="ecritures", verbose_name="Journal")
    periode = models.ForeignKey(PeriodeComptable, on_delete=models.PROTECT, related_name="ecritures", verbose_name="Période")
    numero = models.PositiveIntegerField("Numéro dans le journal")
    date_ecriture = models.DateField("Date de l'écriture")
    libelle = models.CharField("Libellé", max_length=200)
    ref_piece = models.CharField("Référence de la pièce justificative", max_length=200, blank=True)
    cle_idempotence = models.CharField("Clé d'idempotence", max_length=100, blank=True)
    extourne_de = models.OneToOneField("self", on_delete=models.PROTECT, null=True, blank=True, related_name="extourne",
                                       verbose_name="Écriture extournée")
    motif = models.CharField("Motif de l'extourne", max_length=200, blank=True)
    saisi_par = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+", verbose_name="Saisie par")
    cree_le = models.DateTimeField("Enregistrée le", auto_now_add=True)

    class Meta:
        ordering = ["date_ecriture", "pk"]
        constraints = [
            models.UniqueConstraint(fields=["journal", "numero"], name="ecriture_numero_unique_par_journal"),
            models.UniqueConstraint(fields=["user", "cle_idempotence"], condition=~models.Q(cle_idempotence=""),
                                    name="ecriture_cle_unique_par_compte"),
        ]

    def __str__(self):
        return f"écriture n°{self.numero} du {self.date_ecriture} : {self.libelle}"


class LigneEcriture(ModeleImmuable):
    """Une ligne d'écriture : un montant au débit OU au crédit d'un compte, strictement positif ; la base le garantit."""
    erreur_immuabilite = EcritureRefuseeError

    ecriture = models.ForeignKey(EcritureComptable, on_delete=models.PROTECT, related_name="lignes", verbose_name="Écriture")
    compte = models.ForeignKey(FICHE_COMPTE_COMPTABLE, on_delete=models.PROTECT, related_name="lignes_ecriture", verbose_name="Compte")
    debit = models.DecimalField("Débit", max_digits=12, decimal_places=2, default=0)
    credit = models.DecimalField("Crédit", max_digits=12, decimal_places=2, default=0)

    class Meta:
        ordering = ["ecriture", "pk"]
        constraints = [
            models.CheckConstraint(
                condition=(models.Q(debit__gt=0, credit=0) | models.Q(credit__gt=0, debit=0)),
                name="ligne_ecriture_un_seul_cote_positif"),
        ]

    def __str__(self):
        return f"{self.compte} : débit {self.debit} / crédit {self.credit}"
