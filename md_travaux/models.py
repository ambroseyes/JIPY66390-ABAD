from django.db import models


class FICHE_EQUIPEMENT(models.Model):
    date_installation = models.DateField(
        "Date d'installation",
        auto_now=False, 
        auto_now_add=False
    )
    date_dernier_entretien = models.DateField(
        "Date du dernier entretien",
        auto_now=False, 
        auto_now_add=False
    )
    dure_vie_equipement = models.DateField(
        "Duré de vie de l'équipement",
        auto_now=False, 
        auto_now_add=False
    )
    date_proch_entretien = models.DateField(
        "Date du prochain entrétien",
        auto_now=False, 
        auto_now_add=False
    )
    type_entretien = models.ForeignKey(
        "FICHE_TYPE_EQUIPEMENT", 
        on_delete=models.CASCADE,
        null=True,
        blank=True,
    )
    class Meta:
        abstract = True


class FICHE_EQUIPEMENT_GESTION_LOCATIVE(FICHE_EQUIPEMENT):
    periode_demd_attest = models.CharField(
        "Période de demande d'attestation", 
        max_length=200
    )
    entretien_locat = models.BooleanField(
        "Entretien locataire", 
        default=False,
    )
    
    location = models.ForeignKey(
        "FICHE_BIEN", 
        on_delete=models.CASCADE,
        null=True,
        blank=True,
    )
    
    def __str__(self) -> str:
        return f"Équipement locative-{self.id}"



class FICHE_EQUIPEMENT_COPROPRIETE(FICHE_EQUIPEMENT):
    coproprio = models.ForeignKey(
        "Copropriété", 
        on_delete=models.CASCADE,
        null=True,
        blank=True,
    )

    def __str__(self) -> str:
        return f"Équipement copropriété-{self.id}"



class FICHE_TYPE_EQUIPEMENT(models.Model):
    code = models.CharField("Code", max_length=50)
    desigantion = models.CharField("Désigantion", max_length=250)

    def __str__(self) -> str:
        return f"{self.id}-{self.code}-{self.desigantion}"



class FICHE_NUMEROTATION_ORDRE_SERVICE(models.Model):
    racine_numero = models.CharField("Racine des numéro", max_length=4)
    dernier_numro = models.CharField("Dernier numéro", max_length=4)

    def __str__(self) -> str:
        return f"{self.id}-{self.racine_numero}"



class FICHE_PHOTO_SINISTRE(models.Model):
    desigantion = models.CharField(
        "Désignation", 
        max_length=250
    )
    upload = models.ImageField(
        "Image", 
        upload_to="sinistre/%d-%M-%Y"
    )
    sinsitre = models.ForeignKey(
        "FICHE_SINISTRE", 
        on_delete=models.CASCADE
    )
    
    def __str__(self) -> str:
        return f"{self.id}-{self.desigantion}"


class FICHE_CARNET_BORD(models.Model):
    desigantion = models.TextField(
        "Entrez votre texte", 
        max_length=250
    )

    def __str__(self) -> str:
        return f"{self.id}-{self.desigantion}"




class FICHE_TYPE_INCIDENT(models.Model):
    Fields



class FICHE_SINISTRE(models.Model):
    Fields



class FICHE_INTERVENTION(models.Model):
    Fields



class FICHE_ORDRE_SERVICE(models.Model):
    Fields



class FICHE_DOSSIER_TRAVAUX(models.Model):
    Fields



class FICHE_PHOTO(models.Model):
    Fields



class FICHE_TYPE_TRAVAUX(models.Model):
    Fields



class FICHE_AUTRE_INFOS(models.Model):
    Fields



class FICHE_PROPOSITION(models.Model):
    Fields



class FICHE_DEMANDE_AVIS(models.Model):
    Fields






