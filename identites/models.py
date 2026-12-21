"""Identités externes (Google, Microsoft, Apple…), journal d'authentification immuable et flux OIDC en cours.

Une identité externe est repérée par (fournisseur, sujet) : `sujet` est l'identifiant immuable `sub` du fournisseur, jamais l'adresse e-mail.
Aucun jeton du fournisseur n'est conservé. Le flux en cours ne garde que ce qui sert à le terminer (nonce, vérificateur PKCE) et l'efface à l'usage.
"""
from django.conf import settings
from django.db import models
from django.utils import timezone

from core.immuable import ModeleImmuable


class IdentiteExterne(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="identites_externes")
    fournisseur = models.CharField(max_length=32)
    sujet = models.CharField("identifiant immuable chez le fournisseur", max_length=255)
    email = models.EmailField("e-mail connu à la dernière connexion", blank=True)
    email_verifie = models.BooleanField(default=False)
    cree_le = models.DateTimeField(default=timezone.now, editable=False)
    derniere_utilisation = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "identité externe"
        verbose_name_plural = "identités externes"
        constraints = [
            models.UniqueConstraint(fields=["fournisseur", "sujet"], name="identites_fournisseur_sujet_unique"),
            models.UniqueConstraint(fields=["user", "fournisseur"], name="identites_un_compte_par_fournisseur"),
        ]

    def __str__(self) -> str:
        return f"{self.fournisseur} → utilisateur {self.user_id}"


class TypeEvenement(models.TextChoices):
    CONNEXION = "connexion", "Connexion"
    INSCRIPTION = "inscription", "Création de compte"
    LIAISON = "liaison", "Liaison d'une méthode"
    DELIAISON = "deliaison", "Déliaison d'une méthode"
    REAUTH = "reauth", "Ré-authentification"
    ECHEC = "echec", "Échec d'authentification"
    REJEU_REFUSE = "rejeu_refuse", "Rejeu refusé"
    FUSION_REFUSEE = "fusion_refusee", "Fusion automatique refusée"
    LIAISON_REFUSEE = "liaison_refusee", "Liaison refusée"
    DELIAISON_REFUSEE = "deliaison_refusee", "Déliaison refusée"


class Resultat(models.TextChoices):
    SUCCES = "succes", "Succès"
    REFUS = "refus", "Refus"
    ECHEC = "echec", "Échec"


class EvenementIdentite(ModeleImmuable):
    """Journal d'authentification : une ligne écrite ne se modifie ni ne se supprime. Jamais de jeton, de code ni de secret."""

    cree_le = models.DateTimeField(default=timezone.now, editable=False, db_index=True)
    type = models.CharField(max_length=24, choices=TypeEvenement.choices)
    resultat = models.CharField(max_length=8, choices=Resultat.choices)
    fournisseur = models.CharField(max_length=32, blank=True)
    utilisateur_id = models.BigIntegerField(null=True, blank=True, db_index=True)
    empreinte_sujet = models.CharField("empreinte du sujet (pas le sujet)", max_length=16, blank=True)
    code = models.CharField("raison courte, sans donnée sensible", max_length=64, blank=True)
    adresse_ip = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        verbose_name = "événement d'identité"
        verbose_name_plural = "événements d'identité"
        ordering = ["-cree_le", "-pk"]


class Intention(models.TextChoices):
    CONNEXION = "connexion", "Connexion ou création"
    LIAISON = "liaison", "Liaison à un compte connecté"
    REAUTH = "reauth", "Ré-authentification d'un compte connecté"


class FluxAuthentification(models.Model):
    """Un aller-retour vers le fournisseur : `state` (stocké haché), nonce et vérificateur PKCE. Usage unique, durée courte."""

    empreinte_state = models.CharField(max_length=64, unique=True)
    fournisseur = models.CharField(max_length=32)
    intention = models.CharField(max_length=12, choices=Intention.choices)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE, related_name="+")
    nonce = models.CharField(max_length=64, blank=True)
    code_verifier = models.CharField(max_length=128, blank=True)
    cree_le = models.DateTimeField(default=timezone.now)
    expire_le = models.DateTimeField()
    utilise_le = models.DateTimeField(null=True, blank=True)
    # Retour en form_post (Apple) : le code attend ici que la redirection GET (cookie de session présent) le reprenne.
    code_recu = models.CharField(max_length=2048, blank=True)
    donnees_fournisseur = models.JSONField(default=dict, blank=True)
    # Inscription en attente d'acceptation des CGU : profil vérifié par le fournisseur, rien d'autre.
    inscription = models.JSONField(null=True, blank=True)
    inscription_expire_le = models.DateTimeField(null=True, blank=True)
    inscription_consommee = models.BooleanField(default=False)

    class Meta:
        verbose_name = "flux d'authentification"
        verbose_name_plural = "flux d'authentification"
