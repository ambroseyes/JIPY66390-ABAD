from django.db import models
from django.contrib.auth.models import User

from md_extranet.models import FICHE_EXTRANET


        

class FICHE_PROPRIETAIRE_locat(models.Model):  # noqa: N801 - nom historique : table et migrations en dépendent
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="proprietaires",
        verbose_name="Compte auquel appartient la fiche",
        null=True,
        blank=True,
        editable=False,
    )
    name = models.CharField("Nom de propriétaire", max_length=200)
    adress = models.TextField("Adresse", null=True, blank=True)
    email = models.EmailField("Adresse e-mail", max_length=254)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "email"], name="proprietaire_email_unique_par_compte"),
        ]

    def __str__(self):
        return self.name



class FICHE_LOCATAIRE_locat(models.Model):  # noqa: N801 - nom historique : table et migrations en dépendent
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="locataires",
        verbose_name="Compte auquel appartient la fiche",
        null=True,
        blank=True,
        editable=False,
    )
    name = models.CharField("Nom du locataire", max_length=200)
    # Facultatifs : hypothèses de départ, à confirmer avec de vrais utilisateurs.
    email = models.EmailField("Adresse e-mail", max_length=254, blank=True, default="")
    telephone = models.CharField("Téléphone", max_length=30, blank=True, default="")
    adress = models.TextField("Adresse", null=True, blank=True)

    class Meta:
        constraints = [
            # Unique par compte, mais plusieurs locataires sans e-mail restent possibles.
            models.UniqueConstraint(fields=["user", "email"], condition=~models.Q(email=""),
                                    name="locataire_email_unique_par_compte"),
        ]

    def __str__(self):
        return self.name

class FICHE_LOCATION_locat(models.Model):  # noqa: N801 - nom historique : table et migrations en dépendent
    name = models.CharField("Nom de la location", max_length=200)

    def __str__(self):
        return self.name


class FICHE_FOURNISSEUR(models.Model):  # noqa: N801 - nom historique : table et migrations en dépendent
    name = models.CharField("Nom de l'artisan", max_length=200)

    def __str__(self):
        return self.name



class FICHE_CONTACT_locat(models.Model):  # noqa: N801 - nom historique : table et migrations en dépendent
    name = models.CharField("Nom du contact", max_length=200)

    def __str__(self):
        return self.name


class FICHE_BIEN_LOCATIVE_locat(models.Model):  # noqa: N801 - nom historique : table et migrations en dépendent
    designation = models.CharField("Désignation du bien", 
        max_length=200)
    

    def __str__(self):
        return self.designation


class TYPE_BAIL(models.Model):  # noqa: N801 - nom historique : table et migrations en dépendent
    designation = models.CharField("Désignation", 
        max_length=50)

    def __str__(self):
        return self.designation 


class FICHE_IMMEUBLE_locat(models.Model):  # noqa: N801 - nom historique : table et migrations en dépendent
    designation = models.CharField("Désignation", 
        max_length=50)    

    def __str__(self):
        return self.designation



class FICHE_CONTRAT_BAIL_locat(models.Model):  # noqa: N801 - nom historique : table et migrations en dépendent
    designation = models.CharField("Désignation", max_length=200)

    def __str__(self):
        return self.designation




#====================================================================================================================================
#====================================== EXTRANET ====================================================================================
#====================================================================================================================================



class FICHE_INFOS_PROPRIETAIRE_EXTRANET(models.Model):  # noqa: N801 - nom historique : table et migrations en dépendent
    proprietaire = models.OneToOneField(
        FICHE_PROPRIETAIRE_locat, 
        on_delete=models.CASCADE, 
        related_name='extranet_infos'
    )
    extranet = models.ForeignKey(
        FICHE_EXTRANET, 
        on_delete=models.CASCADE, 
        related_name='users_proprio'
    )

    user = models.OneToOneField(
        User, 
        on_delete=models.CASCADE, 
        related_name="proprio_infos"
    )
    iscription = models.BooleanField(default=False)
    email_envoye = models.BooleanField(default=False)

    def __str__(self):
        return f"Extranet du propriétaire -- {self.proprietaire}"


class FICHE_INFOS_LOCATAIRE_EXTRANET(models.Model):  # noqa: N801 - nom historique : table et migrations en dépendent
    locataire = models.OneToOneField(
        FICHE_LOCATAIRE_locat, 
        on_delete=models.CASCADE, 
        related_name='extranet_infos'
    )
    extranet = models.ForeignKey(
        FICHE_EXTRANET, 
        on_delete=models.CASCADE, 
        related_name='users_locataire'
    )

    user = models.OneToOneField(
        User, 
        on_delete=models.CASCADE, 
        related_name="locataire_infos"
    )
    iscription = models.BooleanField(default=False)
    email_envoye = models.BooleanField(default=False)

    def __str__(self):
        return f"Extranet du locataire -- {self.locataire}"


class FICHE_INFOS_CONTACT_EXTRANET(models.Model):  # noqa: N801 - nom historique : table et migrations en dépendent
    contact = models.OneToOneField(FICHE_CONTACT_locat, 
        on_delete=models.CASCADE, related_name='extranet_infos')
    extranet = models.ForeignKey(FICHE_EXTRANET, on_delete=models.CASCADE, 
        related_name='users_contact')
    
    user = models.OneToOneField(
        User, 
        on_delete=models.CASCADE, 
        related_name="contact_infos"
    )
    iscription = models.BooleanField(default=False)
    email_envoye = models.BooleanField(default=False)

    def __str__(self):
        return f"Extranet du contact -- {self.contact}"





