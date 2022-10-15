from django.db import models
from django.contrib.auth.models import User



class FICHE_EXTRANET(models.Model):
    user = models.ForeignKey(User, 
        on_delete=models.CASCADE, 
        verbose_name="Autheur", 
        db_index=True
    )
    nom_enseigne = models.CharField(
        "Nom enseigne", 
        max_length=200,
        unique=True,
        error_messages={'unique':'Nom déjà utilisé'}
    )
    adresse = models.CharField("Adresse", max_length=200)
    code_postal = models.CharField("Code postal", max_length=200)
    ville = models.CharField("Ville", max_length=200)
    pays = models.CharField("Pays", max_length=200)
    tel = models.PositiveIntegerField(
        "Téléphone",
        unique=True,
        error_messages={'unique':'numéro déjà utilisé'}
    )
    portable = models.PositiveIntegerField(
        "Portable",
        null=True, 
        blank=True,
        unique=True,
        error_messages={'unique':'numéro déjà utilisé'}
    )
    email = models.EmailField(
        "Email", 
        max_length=254,
        unique=True,
        error_messages={'unique':'Email déjà utilisé'}
    )
    site_web = models.URLField(
        "Votre site web", 
        null=True, 
        blank=True,
        max_length=254,
        unique=True,
        error_messages={'unique':'Url déjà utilisé'}
    )
    presentation = models.TextField(
        null=True, 
        blank=True
    )
    image_logo = models.ImageField(
        "Logo de présentation", 
        upload_to="extranet/",
        null=True, 
        blank=True
    )

    def __str__(self):
        return f"Etranet -- {self.nom_enseigne}"




















