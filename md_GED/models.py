from django.db import models
from django.contrib.auth.models import User

from md_locative.models import (FICHE_BIEN_LOCATIVE_locat, FICHE_CONTACT_locat, 
                                FICHE_CONTRAT_BAIL_locat, FICHE_IMMEUBLE_locat, 
                                FICHE_PROPRIETAIRE_locat)
from md_syndic.models import FICHE_COPROPRIETE
from md_GED.storage import chemin_document, stockage_prive
from md_GED.validators import valider_fichier
from core import antivirus
from core.models import FichierControle, RattacheAUneAgence



class FICHE_CLASSEUR(RattacheAUneAgence):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
    user = models.ForeignKey(
        User, on_delete=models.CASCADE,
        verbose_name="Autheur", 
        db_index=True
    )
    
    name = models.CharField("Nom du classeur", max_length=200)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "name"], name="classeur_nom_unique_par_compte"),
        ]

    def __str__(self):
        return f"classeur -- {self.name}"

#==========================================================================
#==========================================================================
#=============INFOS POUR AUTRES ENVOIS DE DOCUMENT=========================
#==========================================================================
#==========================================================================
class FICHE_AUTRE_USER(models.Model):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
    designation = models.CharField("Désignation", max_length=200)
    email = models.EmailField("Email")

    def __str__(self):
        return f"Document de -- {self.designation}"



class FICHE_DOCUMENT(RattacheAUneAgence, FichierControle):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="documents_GD",
        verbose_name="Propriétaire du document",
        null=True,
        blank=True,
        editable=False,
    )
    classeur = models.ForeignKey(
        FICHE_CLASSEUR, 
        on_delete=models.RESTRICT, 
        related_name="documents", 
        verbose_name="Classeur lié", 
        blank=True, 
        null=True
    )
    name = models.CharField(
        "Nom du document", 
        max_length=200,
    )
    fichier = models.FileField(
        "Fichier à envoyer", upload_to=chemin_document, storage=stockage_prive, validators=[valider_fichier])
    document_interne = models.BooleanField(default=False)

    #==================================================================================================================================
    #================== OBJET_DE_LIAISON ==============================================================================================
    bien = models.ForeignKey(FICHE_BIEN_LOCATIVE_locat, on_delete=models.RESTRICT,
        related_name='documents_bien', verbose_name="Bien lié", blank=True, null=True)
    copropriete = models.ForeignKey(FICHE_COPROPRIETE, on_delete=models.RESTRICT,
        related_name='documents_copro', verbose_name="Copropriété lié", blank=True, null=True)
    proprietaire = models.ForeignKey(FICHE_PROPRIETAIRE_locat, on_delete=models.RESTRICT,
        related_name='documents_proprio', verbose_name="Propriétaire lié", blank=True, null=True)
    contact = models.ForeignKey(FICHE_CONTACT_locat, on_delete=models.RESTRICT,
        related_name='documents_contact', verbose_name="Contact lié", blank=True, null=True)
    bail = models.ForeignKey(FICHE_CONTRAT_BAIL_locat, on_delete=models.RESTRICT,
        related_name='documents_bail', verbose_name="Contrat de bail lié", blank=True, null=True)
    immeuble = models.ForeignKey(FICHE_IMMEUBLE_locat, on_delete=models.RESTRICT,
        related_name='documents_immeub', verbose_name="Immeuble lié", blank=True, null=True)
    

    # P5.2 : pièce jointe d'une échéance de conformité. RESTRICT : une échéance qui a des pièces ne se supprime pas.
    echeance_conformite = models.ForeignKey(
        "md_conformite.EcheanceConformite", on_delete=models.RESTRICT, related_name="pieces",
        verbose_name="Échéance de conformité liée", null=True, blank=True, editable=False)
    autre_user = models.ForeignKey(
        FICHE_AUTRE_USER, 
        related_name='documents_autre',
        blank=True, 
        null=True, 
        on_delete=models.RESTRICT
    )
    

    class Meta:
        constraints = [
            # Unique par compte (le formulaire l'étend à l'agence) et non pour toute la plateforme : un nom d'une autre
            # agence ne doit ni gêner ni être révélé.
            models.UniqueConstraint(fields=["user", "name"], name="document_nom_unique_par_compte"),
        ]

    def save(self, *args, **kwargs):
        if self.fichier and not getattr(self.fichier, "_committed", True):      # nouveau fichier envoyé : sa quarantaine est décidée avant l'écriture
            self.statut_controle = antivirus.statut_du_flux(self.fichier.file)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"document -- {self.name}"













