"""Plans, quotas, fonctionnalités et abonnement d'une agence. Aucune dépendance aux modules métier : seuls `core` (organisation) et Django."""
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from core.immuable import ImmuabiliteError, ModeleImmuable
from core.models import Organisation


class AbonnementRefuseError(ImmuabiliteError):
    """Une opération d'abonnement est refusée, avec son motif lisible."""


FAMILLES = (("personnel", "Personnel"), ("professionnel", "Professionnel"), ("equipe", "Équipe"), ("entreprise", "Entreprise"))


class Plan(models.Model):
    code = models.SlugField("Code", max_length=40, unique=True)
    nom = models.CharField("Nom", max_length=100)
    prix_mensuel = models.DecimalField("Prix mensuel (€)", max_digits=8, decimal_places=2, validators=[MinValueValidator(Decimal("0"))])
    essai_jours = models.PositiveIntegerField("Durée de l'essai (jours)", default=45)
    actif = models.BooleanField("Proposé à la souscription", default=True)
    famille = models.CharField("Famille d'offre", max_length=15, choices=FAMILLES, blank=True, default="")
    rang = models.PositiveSmallIntegerField("Rang (montée / descente en gamme)", default=0)
    preavis_jours = models.PositiveIntegerField("Préavis avant une descente de formule (jours)", default=30)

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
    # Descente de formule planifiée : le plan actuel reste en vigueur jusqu'à `plan_suivant_le` (période de transition), puis `plan_suivant` s'applique.
    plan_suivant = models.ForeignKey(Plan, on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    plan_suivant_le = models.DateField("Le plan suivant s'applique le", null=True, blank=True)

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

    Registre des événements traités. Le montant et la devise sont vérifiés AVANT l'enregistrement contre le prix du plan (serveur) : voir `abonnements.paiement`.
    """
    fournisseur = models.SlugField("Fournisseur", max_length=40)
    reference = models.CharField("Référence du paiement", max_length=120)
    abonnement = models.ForeignKey(Abonnement, on_delete=models.PROTECT, related_name="paiements")
    montant = models.DecimalField("Montant", max_digits=10, decimal_places=2)
    devise = models.CharField("Devise", max_length=3)
    recu_le = models.DateTimeField("Reçu le", auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["fournisseur", "reference"], name="paiement_unique_par_fournisseur_et_reference")]


class NotificationRefusee(ModeleImmuable):
    """Trace d'une notification AUTHENTIFIÉE (signature valide) refusée pour son contenu : permet le rapprochement avec le fournisseur.

    Jamais la signature, jamais le corps brut, jamais d'en-tête. Les notifications non authentifiées n'y figurent pas (elles sont journalisées seulement :
    sinon n'importe qui pourrait remplir la table). Cas légitimes refusés (annuel, prorata, frais de changement de formule, prix modifié) : décision à prendre.
    """
    erreur_immuabilite = AbonnementRefuseError
    MONTANT, DEVISE, REJEU, INCONNU = "montant_inattendu", "devise_inattendue", "reference_rejouee_incoherente", "abonnement_inconnu"
    MOTIFS = [(MONTANT, "Montant différent du prix du plan"), (DEVISE, "Devise inattendue"),
              (REJEU, "Référence déjà traitée avec un autre contenu"), (INCONNU, "Abonnement inconnu")]

    fournisseur = models.SlugField("Fournisseur", max_length=40)
    reference = models.CharField("Référence reçue", max_length=120)
    abonnement_id = models.PositiveBigIntegerField("Abonnement désigné (sans clé étrangère)", db_index=True)
    montant = models.DecimalField("Montant reçu", max_digits=14, decimal_places=2)
    devise = models.CharField("Devise reçue", max_length=3)
    motif = models.CharField("Motif du refus", max_length=40, choices=MOTIFS)
    recu_le = models.DateTimeField("Reçu le", auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-pk"]


class ChangementFormule(ModeleImmuable):
    """Journal immuable d'un changement de formule : état avant/après, frais calculés, dépassements constatés. Aucun paiement n'est créé ici.

    `reglement` : « sans_frais » (aucun montant dû) ou « a_regler » (montant calculé, À RÉGLER HORS PLATEFORME : rien n'a été encaissé).
    """
    erreur_immuabilite = AbonnementRefuseError
    MONTEE, DESCENTE = "montee", "descente"
    SANS_FRAIS, A_REGLER = "sans_frais", "a_regler"

    abonnement = models.ForeignKey(Abonnement, on_delete=models.PROTECT, related_name="changements")
    cle = models.CharField("Clé d'idempotence", max_length=64, unique=True)
    plan_source = models.ForeignKey(Plan, on_delete=models.PROTECT, null=True, related_name="+")
    plan_cible = models.ForeignKey(Plan, on_delete=models.PROTECT, related_name="+")
    sens = models.CharField(max_length=10, choices=[(MONTEE, "Montée en gamme"), (DESCENTE, "Descente en gamme")])
    frais = models.DecimalField("Frais calculés (€)", max_digits=10, decimal_places=2, default=Decimal("0.00"))
    reglement = models.CharField(max_length=10, choices=[(SANS_FRAIS, "Sans frais"), (A_REGLER, "À régler")])
    effectif_le = models.DateField("Effectif le")
    transition = models.BooleanField("Avec période de transition", default=False)
    depassements = models.JSONField(default=list)
    fonctionnalites_activees = models.JSONField(default=list)
    fonctionnalites_desactivees = models.JSONField(default=list)
    auteur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, related_name="+")
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("pk",)
