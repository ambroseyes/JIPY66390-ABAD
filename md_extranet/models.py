from django.db import models
from django.contrib.auth.models import User

from md_extranet.telephone import TELEPHONE_INTERNATIONAL
from core.models import RattacheAUneAgence



class FICHE_EXTRANET(RattacheAUneAgence):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
    user = models.ForeignKey(User, 
        on_delete=models.CASCADE, 
        verbose_name="Autheur", 
        db_index=True
    )
    nom_enseigne = models.CharField(
        "Nom enseigne", 
        max_length=200
    )
    adresse = models.CharField("Adresse", max_length=200)
    code_postal = models.CharField("Code postal", max_length=200)
    ville = models.CharField("Ville", max_length=200)
    pays = models.CharField("Pays", max_length=200)
    tel = models.CharField(
        "Téléphone", max_length=16, validators=[TELEPHONE_INTERNATIONAL],
        help_text="Format international, par exemple +33612345678"
    )
    portable = models.CharField(
        "Portable", max_length=16, validators=[TELEPHONE_INTERNATIONAL],
        null=True, 
        blank=True
    )
    email = models.EmailField(
        "Email", 
        max_length=254
    )
    site_web = models.URLField(
        "Votre site web", 
        null=True, 
        blank=True,
        max_length=254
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

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['user', 'nom_enseigne'], name='fiche_extranet_nom_enseigne_unique_par_compte'),
            models.UniqueConstraint(fields=['user', 'tel'], name='fiche_extranet_tel_unique_par_compte'),
            models.UniqueConstraint(fields=['user', 'portable'], name='fiche_extranet_portable_unique_par_compte'),
            models.UniqueConstraint(fields=['user', 'email'], name='fiche_extranet_email_unique_par_compte'),
            models.UniqueConstraint(fields=['user', 'site_web'], name='fiche_extranet_site_web_unique_par_compte'),
        ]

    def __str__(self):
        return f"Etranet -- {self.nom_enseigne}"

















