from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from django.utils.text import slugify


#override username(max_length, help_text), email(_unique) and password(max_length, help_text)
#User._meta.get_field('username').validators[1].limit_value = 150
User._meta.get_field('email')._unique = True
User._meta.get_field('email').error_messages = {
        'unique': 'Email déjà pris en compte'
        }
#User._meta.get_field('username').help_text = 'Obligatoire. 150 caractères ou moins. Lettres, chiffres et @/./+/-/_ uniquement.'
User._meta.get_field('password').help_text = 'Il doit contenir au moins 8 caractères.<br> Ne doit pas etre courant.<br> doit etre alphanuméric'


class UserImmoInfos(User):
    first_name = None
    is_superuser = None
    last_name = None
    is_superuser = None
    adresse = models.CharField(max_length = 150, verbose_name="Adresse")
    cplt_adresse = models.TextField(verbose_name="Complément adresse", null=True, blank=True)
    numero_tel1 = models.PositiveIntegerField(verbose_name="Numéro de télephone 1", 
                unique=True, db_index=True, 
                error_messages={'unique':"Ce numéro est déjà pris en compte"})
    numero_tel2 = models.PositiveIntegerField(verbose_name="Numéro de télephone 2", 
                    unique=True, error_messages={'unique':"Ce numéro est déjà pris en compte"})

    class Meta:
        abstract = True
    

class EntrepriseUserImmo(UserImmoInfos):
    numero_siret = models.CharField(max_length = 150, 
            verbose_name="Numéro de siret", unique=True, db_index=True,  
            error_messages={'unique':"Ce numéro est déjà prise en compte"})
    numero_tva_entrep = models.CharField(max_length = 150, db_index=True, 
            verbose_name="Numéro de la tva")
    nom_entreprise = models.CharField(max_length = 150, db_index=True, 
            verbose_name="Nom de l'entreprise", unique=True,
            error_messages={'unique':"Ce nom est déjà pris en compte"})
    nom_representant = models.CharField(max_length = 150, db_index=True, 
            verbose_name="Nom du representant")
    fax_entrep = models.CharField(max_length = 150, 
            verbose_name="Numéro de fax", unique=True, db_index=True, 
            error_messages={'unique':"Ce fax est déjà prise en compte"})
    
    def __str__(self):
        return f"Entreprise : {self.nom_entreprise}"



class EtablissementUserImmo(UserImmoInfos):
    numero_siren = models.CharField(max_length = 150, 
            verbose_name="Numéro de siren", unique=True, db_index=True, 
            error_messages={'unique':"Ce numéro est déjà prise en compte"})
    numero_tva_etabl = models.CharField(max_length = 150, db_index=True, 
            verbose_name="Numéro de la tva")
    nom_etabl = models.CharField(max_length = 150, 
            verbose_name="Nom de l'entreprise", unique=True, db_index=True, 
            error_messages={'unique':"Ce nom est déjà pris en compte"})
    nom_representant_etabl = models.CharField(max_length = 150, db_index=True, 
            verbose_name="Nom du representant",
            error_messages={'unique':"Ce nom est déjà pris en compte"})
    fax_etabl = models.CharField(max_length = 150, db_index=True,
            verbose_name="Numéro de fax", unique=True,
            error_messages={'unique':"Ce fax est déjà prise en compte"})

    def __str__(self):
        return f"Etablissement : {self.nom_etabl}"


class UserImmoNoPro(UserImmoInfos):
    nom_complet = models.CharField(max_length = 150, db_index=True, 
        verbose_name="Nom complet")
    code_postal = models.CharField(max_length = 15, verbose_name="Code postal")

    def __str__(self):
        return f"Particulier : {self.nom_complet}"


class Module(models.Model):
    entrep_user = models.ManyToManyField(EntrepriseUserImmo, blank=True, 
        verbose_name="Liste des utilisateurs entreprises")
    etabl_user = models.ManyToManyField(EtablissementUserImmo, 
     blank=True, verbose_name="Liste des utilisateurs établissement")
    particulier_user = models.ManyToManyField(UserImmoNoPro, blank=True, 
        verbose_name="Liste des utilisateurs particuliers")
    name_module = models.CharField(max_length = 150, unique=True, 
        verbose_name="Nom du module", db_index=True,
        error_messages={'unique':"Ce module existe déjà"})
    slug = models.SlugField(max_length=250, unique=True)
    prix = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Prix du module")
    activated = models.BooleanField(default=False, verbose_name="Module activé ?")
    description = models.TextField(null=True, blank=True, verbose_name="Description du module")
    activated_at = models.DateTimeField(default=timezone.now, verbose_name="Date d'activation")
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)


    class Meta:
        ordering = ('-activated_at',)


    def __str__(self):
        return self.name_module

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name_module)
        super().save(*args, **kwargs)














