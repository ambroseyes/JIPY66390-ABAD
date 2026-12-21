"""Journal immuable des transformations de compte et profil professionnel d'une agence.

Le type de compte vit sur `core.Organisation` (attribut de l'agence) ; ici : la trace (EvenementCompte, écriture seule) et les informations professionnelles collectées
au passage en compte professionnel. Aucune donnée métier n'est copiée ni déplacée par une transformation.
"""
from django.conf import settings
from django.db import models
from django.utils import timezone

from core.immuable import ImmuabiliteError, ModeleImmuable
from core.models import Organisation


class EvenementCompteError(ImmuabiliteError):
    """Une modification ou suppression du journal des transformations a été demandée."""


class ProfilProfessionnel(models.Model):
    organisation = models.OneToOneField(Organisation, on_delete=models.CASCADE, related_name="profil_professionnel")
    raison_sociale = models.CharField("Raison sociale", max_length=200)
    siret = models.CharField("SIRET", max_length=14, blank=True)
    activite = models.CharField("Activité", max_length=200, blank=True)
    telephone = models.CharField("Téléphone professionnel", max_length=30, blank=True)
    adresse = models.CharField("Adresse", max_length=300, blank=True)

    def __str__(self):
        return self.raison_sociale


class ProprieteOrganisation(models.Model):
    """Propriétaire explicite d'une agence (un seul). Sans ligne : le gérant actif le plus ancien est propriétaire implicite (voir `comptes.droits.proprietaire_de`).

    Le propriétaire est distinct du rôle de gérant : une agence peut avoir plusieurs gérants, un seul propriétaire. Il change uniquement par transfert confirmé.
    """

    organisation = models.OneToOneField(Organisation, on_delete=models.CASCADE, related_name="propriete")
    proprietaire = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    depuis = models.DateTimeField(default=timezone.now)


class EvenementCompte(ModeleImmuable):
    """Une transformation appliquée : qui, quand, pourquoi, état avant et après (JSON). Écrit dans la même transaction que le changement."""

    erreur_immuabilite = EvenementCompteError

    scenario = models.CharField(max_length=40, db_index=True)
    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="evenements_compte")
    auteur = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    auteur_identifiant = models.BigIntegerField(null=True, db_index=True)
    cible = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    motif = models.CharField(max_length=200, blank=True)
    avant = models.JSONField(default=dict)
    apres = models.JSONField(default=dict)
    cle = models.CharField("Clé d'idempotence", max_length=120, blank=True)
    cree_le = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["-cree_le", "-pk"]
        constraints = [models.UniqueConstraint(fields=["cle"], condition=~models.Q(cle=""), name="evenement_compte_cle_unique")]

    def __str__(self):
        return f"{self.scenario} — {self.organisation} — {self.cree_le:%Y-%m-%d}"
