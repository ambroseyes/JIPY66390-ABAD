"""Plans, quotas, fonctionnalités et abonnement d'une agence. Aucune dépendance aux modules métier : seuls `core` (organisation) et Django."""
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from core.immuable import ImmuabiliteError, ModeleImmuable
from core.models import Organisation


class AbonnementRefuseError(ImmuabiliteError):
    """Une opération d'abonnement est refusée, avec son motif lisible."""


class Plan(models.Model):
    code = models.SlugField("Code", max_length=40, unique=True)
    nom = models.CharField("Nom", max_length=100)
    prix_mensuel = models.DecimalField("Prix mensuel (€)", max_digits=8, decimal_places=2, validators=[MinValueValidator(Decimal("0"))])
    essai_jours = models.PositiveIntegerField("Durée de l'essai (jours)", default=45)
    actif = models.BooleanField("Proposé à la souscription", default=True)

    def __str__(self):
        return self.nom


class QuotaPlan(models.Model):
    """Limite d'une ressource pour un plan. Pas de ligne : illimité ; une limite à 0 : interdit."""
    plan = models.ForeignKey(Plan, on_delete=models.CASCADE, related_name="quotas")
    ressource = models.SlugField("Ressource", max_length=40)
    limite = models.PositiveIntegerField("Limite")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["plan", "ressource"], name="quota_plan_unique_par_ressource")]

    def __str__(self):
        return f"{self.plan} : {self.ressource} ≤ {self.limite}"


class FonctionnalitePlan(models.Model):
    plan = models.ForeignKey(Plan, on_delete=models.CASCADE, related_name="fonctionnalites")
    code = models.SlugField("Fonctionnalité", max_length=40)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["plan", "code"], name="fonctionnalite_plan_unique")]

    def __str__(self):
        return f"{self.plan} : {self.code}"


class Abonnement(models.Model):
    ESSAI, ACTIF, IMPAYE, SUSPENDU, RESILIE = "essai", "actif", "impaye", "suspendu", "resilie"
    STATUTS = [(ESSAI, "Essai"), (ACTIF, "Actif"), (IMPAYE, "Impayé"), (SUSPENDU, "Suspendu"), (RESILIE, "Résilié")]

    organisation = models.OneToOneField(Organisation, on_delete=models.PROTECT, related_name="abonnement")
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT, related_name="abonnements")
    statut = models.CharField("Statut", max_length=10, choices=STATUTS, default=ESSAI)
    debut = models.DateField("Début")
    essai_fin = models.DateField("Fin de l'essai", null=True, blank=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(statut__in=["essai", "actif", "impaye", "suspendu", "resilie"]),
                                              name="abonnement_statut_connu")]

    def __str__(self):
        return f"{self.organisation} : {self.plan} ({self.get_statut_display()})"


class EvenementAbonnement(ModeleImmuable):
    """Historique immuable des changements de statut : qui, quand, pourquoi."""
    erreur_immuabilite = AbonnementRefuseError

    abonnement = models.ForeignKey(Abonnement, on_delete=models.PROTECT, related_name="evenements")
    de_statut = models.CharField(max_length=10)
    vers_statut = models.CharField(max_length=10)
    motif = models.CharField(max_length=200)
    auteur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, related_name="+")
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["pk"]


class PaiementRecu(models.Model):
    """Un paiement confirmé par un fournisseur. Unique par (fournisseur, référence) : recevoir deux fois la même notification n'en compte qu'une.

    Le montant est enregistré tel que reçu ; il n'est PAS comparé au prix du plan tant que les prix ne sont pas décidés (D-SAAS-1).
    """
    fournisseur = models.SlugField("Fournisseur", max_length=40)
    reference = models.CharField("Référence du paiement", max_length=120)
    abonnement = models.ForeignKey(Abonnement, on_delete=models.PROTECT, related_name="paiements")
    montant = models.DecimalField("Montant", max_digits=10, decimal_places=2)
    devise = models.CharField("Devise", max_length=3)
    recu_le = models.DateTimeField("Reçu le", auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["fournisseur", "reference"], name="paiement_unique_par_fournisseur_et_reference")]
