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
    """Un bail : un locataire principal, des colocataires facultatifs, une période et un loyer.

    Hypothèses de départ (aucun entretien client) : le bien est décrit en texte libre, la nature est une liste fixe,
    le propriétaire et la date de fin sont facultatifs. Les colonnes qui n'existaient pas sont nulles en base pour
    les anciennes lignes ; le formulaire exige les champs utiles.
    """
    STATUT_A_VENIR, STATUT_EN_COURS, STATUT_TERMINE, STATUT_INCOMPLET = "À venir", "En cours", "Terminé", "À compléter"
    NATURES = [("habitation", "Habitation (vide)"), ("meuble", "Habitation meublée"),
               ("commercial", "Commercial"), ("autre", "Autre")]

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="baux", verbose_name="Compte auquel appartient la fiche",
        null=True, blank=True, editable=False,
    )
    designation = models.CharField("Référence du bail", max_length=200)
    nature = models.CharField("Nature du bail", max_length=20, choices=NATURES, default="habitation")
    # PROTECT : un locataire lié à un bail (même terminé) ne disparaît pas en silence avec son historique.
    locataire = models.ForeignKey(
        FICHE_LOCATAIRE_locat, on_delete=models.PROTECT, related_name="baux", verbose_name="Locataire principal",
        null=True, blank=True,
    )
    colocataires = models.ManyToManyField(
        FICHE_LOCATAIRE_locat, related_name="baux_en_colocation", verbose_name="Colocataires", blank=True,
    )
    proprietaire = models.ForeignKey(
        FICHE_PROPRIETAIRE_locat, on_delete=models.PROTECT, related_name="baux", verbose_name="Propriétaire",
        null=True, blank=True,
    )
    adresse_du_bien = models.CharField("Adresse du bien loué", max_length=255, blank=True, default="")
    date_debut = models.DateField("Date de début", null=True, blank=True)
    date_fin = models.DateField("Date de fin (vide : durée indéterminée)", null=True, blank=True)
    loyer_mensuel = models.DecimalField("Loyer mensuel (€)", max_digits=10, decimal_places=2, default=0)
    charges_mensuelles = models.DecimalField("Charges mensuelles (€)", max_digits=10, decimal_places=2, default=0)
    depot_garantie = models.DecimalField("Dépôt de garantie (€)", max_digits=10, decimal_places=2, default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "designation"], name="bail_reference_unique_par_compte"),
            models.CheckConstraint(
                condition=models.Q(date_fin__isnull=True) | models.Q(date_debut__isnull=True)
                | models.Q(date_fin__gte=models.F("date_debut")),
                name="bail_fin_apres_debut"),
            models.CheckConstraint(condition=models.Q(loyer_mensuel__gte=0), name="bail_loyer_positif"),
        ]

    def statut(self, aujourd_hui):
        """À venir, en cours (le jour de fin compris) ou terminé ; « à compléter » si la date de début manque."""
        if self.date_debut is None:
            return self.STATUT_INCOMPLET
        if aujourd_hui < self.date_debut:
            return self.STATUT_A_VENIR
        if self.date_fin is not None and aujourd_hui > self.date_fin:
            return self.STATUT_TERMINE
        return self.STATUT_EN_COURS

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





