from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models
from django.db.models.functions import Lower
from django.contrib.auth.models import User


from md_locative.models import (
    FICHE_FOURNISSEUR,
    FICHE_BIEN_LOCATIVE_locat, 
    FICHE_IMMEUBLE_locat, 
    FICHE_LOCATAIRE_locat, 
    FICHE_LOCATION_locat, 
    FICHE_PROPRIETAIRE_locat
)
from md_syndic.models import FICHE_COPROPRIETE
from core.models import RattacheAUneAgence

MONTANT_POSITIF_OU_NUL = MinValueValidator(Decimal("0"))



class FICHE_EQUIPEMENT(models.Model):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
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


class FICHE_EQUIPEMENT_GESTION_LOCATIVE(FICHE_EQUIPEMENT):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
    periode_demd_attest = models.CharField(
        "Période de demande d'attestation", 
        max_length=200
    )
    entretien_locat = models.BooleanField(
        "Entretien locataire", 
        default=False,
    )
    
    location = models.ForeignKey(
        FICHE_BIEN_LOCATIVE_locat, 
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='location_equimt_infos',
    )
    
    def __str__(self) -> str:
        return f"Équipement locative-{self.id}"



class FICHE_EQUIPEMENT_COPROPRIETE(FICHE_EQUIPEMENT):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
    coproprio = models.ForeignKey(
        FICHE_COPROPRIETE, 
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='coproprio_equimt_infos',
    )

    def __str__(self) -> str:
        return f"Équipement copropriété-{self.id}"



class FICHE_TYPE_EQUIPEMENT(models.Model):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
    code = models.CharField("Code", max_length=50)
    designation = models.CharField(
        "Désigantion", 
        max_length=250,
        db_index=True
    )

    def __str__(self) -> str:
        return f"{self.id}-{self.code}-{self.designation}"



class FICHE_NUMEROTATION_ORDRE_SERVICE(models.Model):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
    racine_numero = models.CharField("Racine des numéro", max_length=4)
    dernier_numro = models.CharField("Dernier numéro", max_length=4)

    def __str__(self) -> str:
        return f"{self.id}-{self.racine_numero}"



class FICHE_PHOTO_SINISTRE(models.Model):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
    designation = models.CharField(
        "Désignation", 
        max_length=250,
        db_index=True
    )
    upload = models.ImageField(
        "Image", 
        upload_to="sinistre/%d-%M-%Y"
    )
    sinistre = models.ForeignKey(
        "FICHE_SINISTRE", 
        on_delete=models.CASCADE,
        related_name='sinistre_photo_infos',
    )
    
    def __str__(self) -> str:
        return f"{self.id}-{self.designation}"


class FICHE_CARNET_BORD(models.Model):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
    date = models.DateField(
        "Date", 
        auto_now=False, 
        auto_now_add=False
    )
    designation = models.TextField(
        "Entrez votre texte", 
        max_length=250,
        db_index=True
    )
    sinistre = models.ForeignKey(
        "FICHE_SINISTRE", 
        on_delete=models.CASCADE,
        related_name='sinistre_carnet_infos',
    )

    def __str__(self) -> str:
        return f"{self.id}-{self.designation}"



class FICHE_TYPE_INCIDENT(models.Model):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
    designation = models.CharField(
        "Désignation", 
        max_length=250,
        db_index=True
    )
    upload = models.ImageField(
        "Image", 
        upload_to="type-incident/%d-%M-%Y"
    )
    # Facultatif et vidé si le sinistre disparaît : un type d'incident est un référentiel, il ne dépend pas d'un sinistre.
    sinistre = models.ForeignKey(
        "FICHE_SINISTRE", 
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sinistre_incident_infos',
    )

    def __str__(self) -> str:
        return f"{self.id}-{self.designation}"



class FICHE_SINISTRE(RattacheAUneAgence):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
    STATUTS = (
        ('ouvert','Ouvert'),
        ('fermer','Fermé/Cloturé'),
    )
    NATURE_INCIDENT = (
        ('administratif', 'Administratif'),
        ('technique', 'Technique')
    )

    designation = models.CharField(
        "Désignation", 
        max_length=250,
        db_index=True
    )
    date = models.DateField(
        "Date", 
        auto_now=False, 
        auto_now_add=False
    )
    statut = models.CharField(
        "Statut", 
        max_length=200,
        choices=STATUTS,
    )
    nature_incident = models.CharField(
        "Nature de l'incident", 
        max_length=250,
        choices=NATURE_INCIDENT,
    )
    type_incident = models.ForeignKey(
        "FICHE_TYPE_INCIDENT", 
        on_delete=models.RESTRICT,  # un type d'incident utilisé ne se supprime pas (avant : emportait tous ses sinistres)
    )
    detail = models.TextField(
        "Détail",
        null=True,
        blank=True,
    )
    infos_pour_interv = models.TextField(
        "Informations pour intervantion",
        null=True,
        blank=True,
    )
    user = models.ForeignKey(
        User, 
        on_delete=models.CASCADE,
        related_name='locataire_sinistre_infos',
    )
    proprietaire = models.ForeignKey(
        FICHE_PROPRIETAIRE_locat, 
        on_delete=models.RESTRICT,
        related_name='proprio_sinistre_infos',
    )
    location = models.ForeignKey(
        FICHE_LOCATION_locat, 
        on_delete=models.RESTRICT,
        related_name='location_sinistre_infos',
    )
    bien = models.ForeignKey(
        FICHE_BIEN_LOCATIVE_locat, 
        on_delete=models.RESTRICT,
        related_name='bien_sinistre_infos',
    )

    def __str__(self) -> str:
        return f"{self.id} sinistre-{self.designation}"


class FICHE_INTERVENTION(models.Model):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent

    STATUTS = (
        ('prevision','Prévision'),
        ('planifie','Planifié'),
        ('en_cours','En cours'),
        ('terminee','Terminée'),
        ('retardee','Retardée'),
        ('annulee','Annulée'),
    )
    date_interv = models.DateField(
        "Date intervantion", 
        auto_now=False, 
        auto_now_add=False,
        db_index=True
    )
    description = models.TextField(
        "Description",
    )
    observations = models.TextField(
        "Observations",
    )
    statut = models.CharField(
        "Statut", 
        max_length=200,
        choices=STATUTS,
    )
    infos_pour_interv = models.TextField(
        "Informations pour intervantion",
        null=True,
        blank=True,
    )
    lieu_interv_bien = models.ForeignKey(
        FICHE_BIEN_LOCATIVE_locat, 
        on_delete=models.CASCADE,
        verbose_name="Bien sur lequel intervenir",
        null=True,
        blank=True,
        related_name='bien_interv_infos',
    )
    lieu_interv_imm = models.ForeignKey(
        FICHE_IMMEUBLE_locat, 
        on_delete=models.CASCADE,
        verbose_name="Immeuble sur lequel intervenir",
        null=True,
        blank=True,
        related_name='immeuble_interv_infos',
    )
    lieu_interv_locat = models.ForeignKey(
        FICHE_LOCATAIRE_locat, 
        on_delete=models.CASCADE,
        verbose_name="Locataire sur lequel intervenir",
        null=True,
        blank=True,
        related_name='locataire_interv_infos',
    )
    dossier_travaux = models.ForeignKey(
        "FICHE_DOSSIER_TRAVAUX", 
        on_delete=models.CASCADE,
        verbose_name="Dossier travaux",
        related_name='dossier_travaux_interv_infos',
    )
    sinistre = models.ForeignKey(
        FICHE_SINISTRE, 
        on_delete=models.CASCADE,
        verbose_name="Sinistre",
        related_name='sinistre_interv_infos',
    )
    ordre_service = models.ForeignKey(
        "FICHE_ORDRE_SERVICE", 
        on_delete=models.CASCADE,
        verbose_name="Ordre de service",
        related_name='ordre_service_interv_infos',
    )
    
    def __str__(self) -> str:
        return f"{self.id}-intervention"



class FICHE_ORDRE_SERVICE(RattacheAUneAgence):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
    date_creation = models.DateField(
        "Date de création", 
        auto_now=False, 
        auto_now_add=False
    )
    designation = models.CharField(
        "Désignation", 
        max_length=250,
        db_index=True
    )
    numero_os = models.IntegerField(
        "Numéro OS", 
        db_index=True
    )
    montant_os = models.DecimalField(
        "Montant OS", 
        max_digits=12, decimal_places=2,
        validators=[MinValueValidator(Decimal("0"))],
        db_index=True
    )
    date_deb_travaux = models.DateField(
        "Date début des travaux", 
        auto_now=False, 
        auto_now_add=False
    )
    date_fin_travaux = models.DateField(
        "Date de fin des travaux", 
        auto_now=False, 
        auto_now_add=False
    )
    date_validation = models.DateField(
        "Date de validation des travaux", 
        auto_now=False, 
        auto_now_add=False
    )
    notes = models.TextField(
        "Notes",
        null=True,
        blank=True,
    )
    email_destinataire = models.CharField(
        "Email du destinataire", 
        max_length=250,
        unique=True,
        db_index=True
    )
    detail_ordre_service = models.TextField(
        "Détail sur l'ordre service",
        null=True,
        blank=True,
    )
    dossier_travaux = models.ForeignKey(
        "FICHE_DOSSIER_TRAVAUX", 
        on_delete=models.CASCADE,
        verbose_name="Dossier travaux",
        related_name='dossier_travaux_orde_serv_infos',
    )
    sinistre = models.ForeignKey(
        "FICHE_SINISTRE", 
        on_delete=models.CASCADE,
        related_name='sinistre_orde_serv_infos',
    )
    user = models.ForeignKey(
        User, 
        on_delete=models.CASCADE,
        verbose_name="Autheur",
        related_name='user_orde_serv_infos',
    )
    

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(montant_os__gte=0), name="ordre_service_montant_positif_ou_nul"),
        ]

    def __str__(self) -> str:
        return f"{self.id}-{self.designation}"



class FICHE_DOSSIER_TRAVAUX(RattacheAUneAgence):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
    STATUTS = (
        ('prevision','Prévision'),
        ('en_attente','En attente'),
        ('en_cours','En cours'),
        ('terminee','Terminée'),
    )
    reference_travaux = models.CharField(
        "Réference travaux", 
        max_length=250,
        db_index=True
    )
    designation = models.CharField(
        "Désignation", 
        max_length=250,
        db_index=True
    )
    fin_travaux = models.BooleanField(
        "Fin des travaux",
        default=False
    )
    date_deb = models.DateField(
        "Date de début", 
        auto_now=False, 
        auto_now_add=False
    )
    date_fin = models.DateField(
        "Date de fin", 
        auto_now=False, 
        auto_now_add=False
    )
    statut = models.CharField(
        "Statut",
        max_length=200,
        choices=STATUTS
    )
    type_travaux = models.ForeignKey(
        "FICHE_TYPE_TRAVAUX", 
        on_delete=models.RESTRICT,
        verbose_name="Type de travaux",
        related_name='type_travo_dossier_travaux_infos',
    )
    user = models.ForeignKey(User, 
        on_delete=models.CASCADE,
        verbose_name="Autheur",
        related_name='user_dossier_travaux_infos',
    )
    proprietaire = models.ForeignKey(
        FICHE_PROPRIETAIRE_locat, 
        on_delete=models.RESTRICT,
        verbose_name="Propriétaire",
        null=True,
        blank=True,
        related_name='proprio_dossier_travaux_infos',
    )
    location = models.ForeignKey(
        FICHE_LOCATION_locat, 
        on_delete=models.RESTRICT,
        verbose_name="Location",
        null=True,
        blank=True,
        related_name='proprio_dossier_travaux_infos',
    )
    bien = models.ForeignKey(
        FICHE_BIEN_LOCATIVE_locat, 
        on_delete=models.RESTRICT,
        verbose_name="Bien",
        null=True,
        blank=True,
        related_name='proprio_dossier_travaux_infos',
    )
    description_travaux = models.CharField(
        "Description", 
        max_length=250, 
        null=True, 
        blank=True
    )
    infos_en_indisp_cplt = models.CharField(
        "Infos indispensable complémentaire", 
        max_length=250, 
        null=True, blank=True
    )
    

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['user', 'reference_travaux'], name='fiche_dossier_travaux_reference_travaux_unique_par_compte'),
            models.UniqueConstraint(fields=['user', 'designation'], name='fiche_dossier_travaux_designation_unique_par_compte'),
        ]

    def __str__(self) -> str:
        return f"{self.id}-{self.designation}"



class FICHE_PHOTO(models.Model):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
    designation = models.CharField(
        "Désignation", 
        max_length=250,
        unique=True
    )
    upload = models.ImageField(
        "Votre image", 
        upload_to="dossier-travaux"
    )
    dossier_travaux = models.ForeignKey(
        FICHE_DOSSIER_TRAVAUX, 
        on_delete=models.CASCADE,
        verbose_name="Dossier travaux",
        related_name='dossier_travaux_photos',
    )

    def __str__(self) -> str:
        return f"{self.id}-{self.designation}"



class FICHE_TYPE_TRAVAUX(RattacheAUneAgence):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
    """Type de travaux : référentiel PROPRE À UNE AGENCE (D-IAM-8). L'unicité n'est plus mondiale : un même nom existe dans deux agences."""
    designation = models.CharField("Nom de la catégorie", max_length=250)

    class Meta:
        constraints = [models.UniqueConstraint(Lower("designation"), "organisation", name="type_travaux_designation_unique_par_agence")]

    def __str__(self) -> str:
        return f"{self.id}-{self.designation}"


class FICHE_AUTRE_INFOS(models.Model):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
    artisan = models.ForeignKey(
        FICHE_FOURNISSEUR, 
        on_delete=models.RESTRICT
    )
    sinistre = models.ForeignKey(
        FICHE_SINISTRE, 
        on_delete=models.RESTRICT
    )
    montant_ht = models.DecimalField(
        "Montant HT",
        max_digits=10, 
        decimal_places=2,
        validators=[MONTANT_POSITIF_OU_NUL],
    )
    tva = models.DecimalField(
        "TVA", 
        max_digits=10, 
        decimal_places=2,
        validators=[MONTANT_POSITIF_OU_NUL],
    )
    montant_ttc = models.DecimalField(
        "Montant TTC", 
        max_digits=10, 
        decimal_places=2,
        validators=[MONTANT_POSITIF_OU_NUL],
        null=True,
        blank=True,
    )
    acomptes = models.DecimalField(
        "Acomptes", 
        max_digits=10, 
        decimal_places=2,
        validators=[MONTANT_POSITIF_OU_NUL],
        null=True,
        blank=True,
    )
    reste_payer = models.DecimalField(
        "Reste à payer",
        max_digits=10, 
        decimal_places=2,
        null=True,
        blank=True,
    )
    dossier_travaux = models.ForeignKey(
        FICHE_DOSSIER_TRAVAUX, 
        on_delete=models.CASCADE,
        verbose_name="Dossier travaux",
        related_name='dossier_travaux_infos',
    )

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(montant_ht__gte=0, tva__gte=0, montant_ttc__gte=0, acomptes__gte=0),
                                   name='fiche_autre_infos_montants_positifs_ou_nuls'),
        ]

    def __str__(self):
        return f"{self.dossier_travaux}--infos supplémentaire"


class COMMONFIELD_PROPOSITION(models.Model):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
    date = models.DateField(
        "Date", 
        auto_now=False, 
        auto_now_add=False
    )
    reference_devis = models.CharField(
        "Réference du devis", 
        max_length=250,
        unique=True,
        db_index=True
    )
    montant_ht = models.DecimalField(
        "Montant HT", 
        max_digits=10, 
        decimal_places=2,
        validators=[MONTANT_POSITIF_OU_NUL],
    )
    tva = models.DecimalField(
        "TVA", 
        max_digits=10, 
        decimal_places=2,
        validators=[MONTANT_POSITIF_OU_NUL],
    )
    montant_ttc = models.DecimalField(
        "Montant TTC", 
        max_digits=10, 
        decimal_places=2,
        validators=[MONTANT_POSITIF_OU_NUL],
    )
    fin_validite = models.DateField(
        "Fin de validité", 
        auto_now=False, 
        auto_now_add=False
    )
    detail = models.TextField(
        "Détail",
        null=True,
        blank=True
    )
    appreciation_glob_prop = models.BooleanField(
        "Appréciation gloable",
        default=False
    )
    point_negatif = models.CharField(
        "Point négatif", 
        max_length=250,
        null=True,
        blank=True
    )
    point_positif = models.CharField(
        "Point positf", 
        max_length=250,
        null=True,
        blank=True
    )

    class Meta:
        abstract = True
        constraints = [
            models.CheckConstraint(condition=models.Q(montant_ht__gte=0, tva__gte=0, montant_ttc__gte=0),
                                   name='%(class)s_montants_positifs_ou_nuls'),
        ]




class FICHE_PROPOSITION_TRAVAUX(COMMONFIELD_PROPOSITION):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
    dossier_travaux = models.ForeignKey(
        FICHE_DOSSIER_TRAVAUX, 
        on_delete=models.CASCADE,
        verbose_name="Dossier travaux",
        related_name='dossier_travaux_demande_avis',
    )
    fournisseur = models.ForeignKey(
        FICHE_FOURNISSEUR, 
        on_delete=models.RESTRICT,
        related_name='fournisseur_proposition_travo',
    )

    def __str__(self):
        return f"{self.id}-proposition dossier travaux"

class FICHE_PROPOSITION_SINISTRE(COMMONFIELD_PROPOSITION):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
    sinistre = models.ForeignKey(
        FICHE_SINISTRE, 
        on_delete=models.CASCADE,
        verbose_name="Sinistre",
        related_name='sinistre_propositions',
    )
    fournisseur = models.ForeignKey(
        FICHE_FOURNISSEUR, 
        on_delete=models.RESTRICT,
        related_name='fournisseur_propositions_sinistre',
    )

    def __str__(self):
        return f"{self.id}-proposition sinistre"




class COMMONFIELD_DEMANDE_DEVIS(models.Model):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
    date = models.DateField(
        "Date", 
        auto_now=False, 
        auto_now_add=False
    )
    libelle = models.CharField(
        "Libelle", 
        max_length=250,
        unique=True
    )
    detail = models.TextField(
        "Détail",
        null=True,
        blank=True
    )
    
    class Meta:
        abstract=True



class FICHE_DEMANDE_AVIS_SINISTRE(COMMONFIELD_DEMANDE_DEVIS):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
    sinistre = models.ForeignKey(
        "FICHE_SINISTRE", 
        on_delete=models.CASCADE,
        related_name='sinistre_demandes_avis',
    )
    fournisseur = models.ForeignKey(
        FICHE_FOURNISSEUR, 
        on_delete=models.RESTRICT,
        related_name='fournisseur_demandes_avis_sinistre',
    )

    class Meta:
        indexes = [models.Index(fields=['id', 'libelle'])]
        
    def __str__(self):
        return f"{self.id}-demande dévis sinistre"




class FICHE_DEMANDE_AVIS_TRAVAUX(COMMONFIELD_DEMANDE_DEVIS):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
    dossier_travaux = models.ForeignKey(
        "FICHE_DOSSIER_TRAVAUX", 
        on_delete=models.CASCADE,
        related_name='dossier_travaux_demandes_avis',
    )
    fournisseur = models.ForeignKey(
        FICHE_FOURNISSEUR, 
        on_delete=models.RESTRICT,
        related_name='fournisseur_demandes_avis_travo',
    )

    class Meta:
        indexes = [models.Index(fields=['id', 'libelle'])]
        
    def __str__(self):
        return f"{self.id}-demande dévis dossier travaux"



