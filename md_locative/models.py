from django.db import models
from django.contrib.auth.models import User

from md_extranet.models import FICHE_EXTRANET


        

class FICHE_PROPRIETAIRE_locat(models.Model):
    name = models.CharField("Nom de propriétaire", max_length=200)
    adress = models.TextField(null=True, blank=True)
    email = models.EmailField(
        "Email", 
        max_length=254,
        unique=True,
        error_messages={'unique':'Email déjà utilisé'}
    )

    def __str__(self):
        return self.name



class FICHE_LOCATAIRE_locat(models.Model):
    name = models.CharField("Nom du locataire", max_length=200)

    def __str__(self):
        return self.name

class FICHE_LOCATION_locat(models.Model):
    name = models.CharField("Nom de la location", max_length=200)

    def __str__(self):
        return self.name


class FICHE_FOURNISSEUR(models.Model):
    name = models.CharField("Nom de l'artisan", max_length=200)

    def __str__(self):
        return self.name



class FICHE_CONTACT_locat(models.Model):
    name = models.CharField("Nom du contact", max_length=200)

    def __str__(self):
        return self.name


class FICHE_BIEN_LOCATIVE_locat(models.Model):
    designation = models.CharField("Désignation du bien", 
        max_length=200)
    

    def __str__(self):
        return self.designation


class TYPE_BAIL(models.Model):
    designation = models.CharField("Désignation", 
        max_length=50)

    def __str__(self):
        return self.designation 


class FICHE_IMMEUBLE_locat(models.Model):
    designation = models.CharField("Désignation", 
        max_length=50)    

    def __str__(self):
        return self.designation



class FICHE_CONTRAT_BAIL_locat(models.Model):
    designation = models.CharField("Désignation", max_length=200)

    def __str__(self):
        return self.designation




#====================================================================================================================================
#====================================== EXTRANET ====================================================================================
#====================================================================================================================================


class Commun_Infos_Extranet(User):
    iscription = models.BooleanField(default=False)
    email_envoye = models.BooleanField(default=False)

    class Meta:
        abstract=True


class FICHE_INFOS_PROPRIETAIRE_EXTRANET(Commun_Infos_Extranet):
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

    def __str__(self):
        return f"Extranet du propriétaire -- {self.proprietaire}"


class FICHE_INFOS_LOCATAIRE_EXTRANET(Commun_Infos_Extranet):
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

    def __str__(self):
        return f"Extranet du locataire -- {self.proprietaire}"


class FICHE_INFOS_CONTACT_EXTRANET(Commun_Infos_Extranet):
    contact = models.OneToOneField(FICHE_CONTACT_locat, 
        on_delete=models.CASCADE, related_name='extranet_infos')
    extranet = models.ForeignKey(FICHE_EXTRANET, on_delete=models.CASCADE, 
        related_name='users_contact')

    def __str__(self):
        return f"Extranet du contact -- {self.proprietaire}"





