"""Agence (Organisation), membre et rôle : fondation de l'isolation entre clients (ADR-0004, décision D2).

Une agence par utilisateur, trois rôles. L'organisation est la frontière de tenant ; son application
aux modules métier se fait par incréments (R2.2), pas ici.
"""
import datetime

from django.conf import settings
from django.db import models
from django.utils import timezone


class Role(models.TextChoices):
    GERANT = "gerant", "Gérant"
    COLLABORATEUR = "collaborateur", "Collaborateur"
    LECTURE_SEULE = "lecture_seule", "Lecture seule"


class Organisation(models.Model):
    nom = models.CharField("Nom de l'agence", max_length=200)
    cree_le = models.DateTimeField("Créée le", auto_now_add=True)

    def __str__(self):
        return self.nom


class Membre(models.Model):
    organisation = models.ForeignKey(Organisation, on_delete=models.CASCADE, related_name="membres")
    # OneToOne : une agence par utilisateur (D2).
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="membre")
    role = models.CharField("Rôle", max_length=20, choices=Role.choices, default=Role.COLLABORATEUR)

    def __str__(self):
        return f"{self.user} — {self.get_role_display()} — {self.organisation}"


# Rôles qu'une invitation peut accorder : jamais « gérant » (une promotion est une action distincte).
INVITABLE_ROLES = (Role.COLLABORATEUR, Role.LECTURE_SEULE)
VALIDITE_INVITATION = datetime.timedelta(days=7)


class InvitationQuerySet(models.QuerySet):
    def en_attente(self):
        return self.filter(utilisee_le__isnull=True, revoquee_le__isnull=True, expire_le__gt=timezone.now())


class Invitation(models.Model):
    """Invitation d'une adresse à rejoindre une agence. Le jeton n'est jamais conservé : seul son hachage l'est."""

    organisation = models.ForeignKey(Organisation, on_delete=models.CASCADE, related_name="invitations")
    email = models.EmailField("Adresse invitée")
    role = models.CharField("Rôle", max_length=20, choices=[(r.value, r.label) for r in INVITABLE_ROLES])
    jeton_hash = models.CharField(max_length=64, unique=True)
    cree_le = models.DateTimeField(auto_now_add=True)
    expire_le = models.DateTimeField()
    utilisee_le = models.DateTimeField(null=True, blank=True)
    revoquee_le = models.DateTimeField(null=True, blank=True)
    invite_par = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="+")

    objects = InvitationQuerySet.as_manager()

    class Meta:
        ordering = ["-id"]

    def est_valide(self):
        return self.utilisee_le is None and self.revoquee_le is None and self.expire_le > timezone.now()

    def __str__(self):
        return f"Invitation {self.pk} — {self.organisation}"
