"""Agence (Organisation), membre et rôle : fondation de l'isolation entre clients (ADR-0004, décision D2).

Une agence par utilisateur, trois rôles. L'organisation est la frontière de tenant ; son application
aux modules métier se fait par incréments (R2.2), pas ici.
"""
from django.conf import settings
from django.db import models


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
