"""Profil progressif : tout est facultatif, un compte venu d'un fournisseur externe n'a que son nom et son e-mail.

Le nom et le prénom restent sur `auth.User` ; l'adresse e-mail aussi. Les données saisies à l'inscription (`accounts.UserImmoNoPro`,
`EntrepriseUserImmo`, `EtablissementUserImmo`) ne sont pas dupliquées : `profils.valeurs` les lit en repli tant que ce profil ne les remplace pas.
"""
from django.conf import settings
from django.db import models


class TypeUtilisateur(models.TextChoices):
    """Type DÉCLARÉ par la personne (aide à adapter les questions). Ce n'est pas le type de compte contractuel ni l'abonnement."""
    PERSONNEL = "personnel", "Personnel"
    PROFESSIONNEL = "professionnel", "Professionnel"
    EQUIPE = "equipe", "Équipe"
    ENTREPRISE = "entreprise", "Entreprise"


class TypeActivite(models.TextChoices):
    AGENCE = "agence_immobiliere", "Agence immobilière"
    ADMINISTRATEUR = "administrateur_biens", "Administrateur de biens / syndic"
    GESTIONNAIRE = "gestionnaire_locatif", "Gestionnaire locatif"
    BAILLEUR = "proprietaire_bailleur", "Propriétaire bailleur"
    PROMOTEUR = "promoteur", "Promoteur"
    TRAVAUX = "artisan_travaux", "Artisan / entreprise de travaux"
    AUTRE = "autre", "Autre activité"


class Langue(models.TextChoices):
    FRANCAIS = "fr", "Français"
    ANGLAIS = "en", "English"


class StatutProfil(models.TextChoices):
    """Statut EXPLICITE posé par un opérateur ou un processus de vérification (jamais par l'utilisateur). Vide = aucun statut particulier."""
    EN_VERIFICATION = "en_verification", "En vérification"
    SUSPENDU = "suspendu", "Suspendu"


class ProfilUtilisateur(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profil")
    telephone = models.CharField("Téléphone", max_length=20, blank=True)
    adresse = models.CharField("Adresse", max_length=200, blank=True)
    complement_adresse = models.CharField("Complément d'adresse", max_length=200, blank=True)
    code_postal = models.CharField("Code postal", max_length=12, blank=True)
    ville = models.CharField("Ville", max_length=100, blank=True)
    pays = models.CharField("Pays", max_length=2, blank=True, help_text="Code ISO 3166-1 alpha-2.")
    type_utilisateur = models.CharField("Type d'utilisateur", max_length=20, blank=True, choices=TypeUtilisateur.choices)
    type_activite = models.CharField("Type d'activité", max_length=30, blank=True, choices=TypeActivite.choices)
    raison_sociale = models.CharField("Nom de l'activité ou de l'entreprise", max_length=200, blank=True)
    identifiant_entreprise = models.CharField("Numéro d'immatriculation (SIRET en France)", max_length=30, blank=True)
    numero_tva = models.CharField("Numéro de TVA", max_length=30, blank=True)
    fonction = models.CharField("Fonction", max_length=100, blank=True)
    alertes_sms = models.BooleanField("Recevoir des alertes par SMS", default=False)
    langue = models.CharField("Langue", max_length=2, choices=Langue.choices, default=Langue.FRANCAIS)
    statut = models.CharField("Statut explicite", max_length=20, blank=True, choices=StatutProfil.choices, default="")
    cree_le = models.DateTimeField(auto_now_add=True)
    modifie_le = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "profil utilisateur"
        verbose_name_plural = "profils utilisateur"

    def __str__(self) -> str:
        return f"Profil de {self.user_id}"
