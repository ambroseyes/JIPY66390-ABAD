from django.contrib.auth.models import User

#from phonenumber_field.modelfields import PhoneNumberField
from django.core.validators import RegexValidator
from django.db import models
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


phone_regex = RegexValidator(
    regex=r'^\+?1?\d{9,15}$', 
    message="Le numéro de téléphone doit être saisi au format : '+237699806665'. Jusqu'à 15 chiffres autorisés."
)

# [0-9] et non \d : \d accepterait aussi les chiffres d'autres écritures ; \A et \Z : pas de fin de ligne tolérée.
numero_siret_regex = RegexValidator(
    regex=r'\A[0-9]{14}\Z',
    message="Le numéro de SIRET doit avoir exactement 14 chiffres."
)

numero_siren_regex = RegexValidator(
    regex=r'^\+?1?\d{9,9}$', 
    message="Le numéro de siren doit avoir 09 chiffres autorisés."
)

class EntrepriseUserImmo(models.Model):
    user = models.OneToOneField(
        User, 
        on_delete=models.CASCADE, 
        related_name="entrep"
    )
    numero_siret = models.CharField(
        max_length=14,
        verbose_name="Numéro de siret", unique=True,
        error_messages={'unique':"Ce numéro est déjà prise en compte"},
        help_text="Numéro de siret",
        validators=[numero_siret_regex]
    )
    numero_tva_entrep = models.CharField(
        max_length = 14, db_index=True, 
        verbose_name="Numéro de la tva",
        help_text="Numéro de la tva"
    )
    nom_entreprise = models.CharField(
        max_length = 150, db_index=True, 
        verbose_name="Nom de l'entreprise", unique=True,
        error_messages={'unique':"Ce nom est déjà pris en compte"},
        help_text="Nom de l'entreprise"
    )
    nom_representant = models.CharField(
        max_length = 150, db_index=True, 
        verbose_name="Nom du representant",
        help_text="Nom du representant"
    )
    email_entrep = models.CharField(
        max_length = 150, db_index=True, 
        verbose_name="Email de l'entreprise",
        help_text="Email de l'entreprise"
    )
    fax_entrep = models.CharField(
        max_length = 15, 
        verbose_name="Numéro de fax", unique=True, db_index=True, 
        error_messages={'unique':"Ce fax est déjà prise en compte"},
        help_text="Numéro de fax",
        validators=[phone_regex]
    )
    adresse = models.CharField(
        max_length = 150, 
        verbose_name="Adresse",
        help_text="Entrez votre adresse"
    )
    code_postal = models.CharField(
        max_length = 15, 
        verbose_name="Code postal",
        help_text="Entrez votre code postal"
    )
    cplt_adresse = models.TextField(
        verbose_name="Complément adresse", 
        null=True, blank=True,
        help_text="Complément adresse")

    numero_tel1 = models.CharField(
        verbose_name="Numéro de télephone", 
        unique=True, db_index=True, 
        error_messages={'unique':"Ce numéro est déjà pris en compte"},
        help_text="Entrez votre numéro de télephone",
        validators=[phone_regex],
        max_length=15
    )
    numero_tel2 = models.CharField(
        verbose_name="Portable", 
        unique=True, 
        error_messages={'unique':"Ce numéro est déjà pris en compte"},
        help_text="Entrez votre numéro de portable",
        validators=[phone_regex],
        max_length=15
    )
    
    actived = models.BooleanField(
        "Accepter les conditions d'utilisations", 
        default=False,
    )
    
    def __str__(self):
        return f"Entreprise : {self.nom_entreprise}"



class EtablissementUserImmo(models.Model):
    user = models.OneToOneField(
        User, 
        on_delete=models.CASCADE, 
        related_name="etabl"
    )
    numero_siren = models.CharField(
        max_length = 150, 
        verbose_name="Numéro de siren", 
        unique=True, db_index=True, 
        error_messages={'unique':"Ce numéro est déjà prise en compte"},
        help_text="Votre numéro de siren",
        validators=[numero_siren_regex]
    )
    numero_tva_etabl = models.CharField(
        max_length = 14, db_index=True, 
        verbose_name="Numéro de la tva",
        help_text="Votre numéro de la tva"
    )
    nom_etabl = models.CharField(
        max_length = 150, 
        verbose_name="Nom de l'entreprise", 
        unique=True, db_index=True, 
        error_messages={'unique':"Ce nom est déjà pris en compte"},
        help_text="Nom de l'entreprise"
    )
    nom_representant_etabl = models.CharField(
        max_length = 150, db_index=True, 
            verbose_name="Nom du representant",
            help_text="Nom du representant",
            error_messages={'unique':"Ce nom est déjà pris en compte"})
    fax_etabl = models.CharField(
        max_length = 15, db_index=True,
        verbose_name="Numéro de fax", unique=True,
        error_messages={'unique':"Ce fax est déjà prise en compte"},
        help_text="Numéro de fax",
        validators=[phone_regex]
    )
    adresse = models.CharField(
        max_length = 150, 
        verbose_name="Adresse",
        help_text="Entrez votre adresse"
    )
    code_postal = models.CharField(
        max_length = 15, 
        verbose_name="Code postal",
        help_text="Entrez votre code postal"
    )
    cplt_adresse = models.TextField(
        verbose_name="Complément adresse", 
        null=True, blank=True,
        help_text="Complément adresse")

    numero_tel1 = models.CharField(
        verbose_name="Numéro de télephone", 
        unique=True, db_index=True, 
        error_messages={'unique':"Ce numéro est déjà pris en compte"},
        help_text="Entrez votre numéro de télephone",
        validators=[phone_regex],
        max_length=15
    )
    numero_tel2 = models.CharField(
        verbose_name="Portable", 
        unique=True, 
        error_messages={'unique':"Ce numéro est déjà pris en compte"},
        help_text="Entrez votre numéro de portable",
        validators=[phone_regex],
        max_length=15
    )
    
    actived = models.BooleanField(
        "Accepter les conditions d'utilisations", 
        default=False,
    )


    def __str__(self):
        return f"Etablissement : {self.nom_etabl}"


class UserImmoNoPro(models.Model):
    user = models.OneToOneField(
        User, 
        on_delete=models.CASCADE, 
        related_name="particulier"
    )
    nom = models.CharField(
        max_length = 200, 
        db_index=True, 
        verbose_name="Nom",
        help_text="Votre nom"
    )
    prenom = models.CharField(
        max_length = 200, 
        db_index=True, 
        verbose_name="Prénom",
        help_text="Entrez votre prénom"
    )

    adresse = models.CharField(
        max_length = 200, 
        verbose_name="Adresse",
        help_text="Entrez votre adresse"
    )
    code_postal = models.CharField(
        max_length = 15, 
        verbose_name="Code postal",
        help_text="Entrez votre code postal"
    )
    cplt_adresse = models.TextField(
        verbose_name="Complément adresse", 
        null=True, blank=True,
        help_text="Complément adresse")

    numero_tel1 = models.CharField(
        verbose_name="Numéro de télephone", 
        unique=True, db_index=True, 
        error_messages={'unique':"Ce numéro est déjà pris en compte"},
        help_text="Entrez votre numéro de télephone",
        validators=[phone_regex],
        max_length=15
    )
    numero_tel2 = models.CharField(
        verbose_name="Portable", 
        unique=True, 
        error_messages={'unique':"Ce numéro est déjà pris en compte"},
        help_text="Entrez votre numéro de portable",
        validators=[phone_regex],
        max_length=15
    )
    
    actived = models.BooleanField(
        "Accepter les conditions d'utilisations", 
        default=False,
    )
   

    def __str__(self):
        return f"Particulier : {self.nom}"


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
        constraints = [models.CheckConstraint(condition=models.Q(prix__gte=0), name="module_prix_positif_ou_nul")]


    def __str__(self):
        return self.name_module

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name_module)
        super().save(*args, **kwargs)



class ConditionUser(models.Model):

    CHOIX_USER = (
        ('pro', 'Professionnel'),
        ('part', 'Particulier'),
        ('entrep', 'Entreprise'),
    )

    type_user = models.CharField(
        verbose_name="Type d'utilisateur",
        max_length=200,
        choices=CHOIX_USER,
        unique=True
    )
    
    description = models.TextField(
        verbose_name="Condition d'utilisation",
        unique=True
    )

    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('-created',)


    def __str__(self):
        return f"Condition pour - {self.type_user}"












