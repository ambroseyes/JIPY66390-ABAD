from django.db import models
from django.contrib.auth.models import User

from md_locative.models import FICHE_BIEN_LOCATIVE_locat, FICHE_CONTRAT_BAIL_locat
from core.models import RattacheAUneAgence




class FICHE_ELEMENT(RattacheAUneAgence):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
    user = models.ForeignKey(User, on_delete=models.CASCADE, 
            verbose_name="Autheur", db_index=True)
    designation = models.CharField("Désignation",max_length=200)
    description = models.TextField("Description", null=True, blank=True)
    observation = models.TextField("Observations", null=True, blank=True)
    ordre = models.PositiveIntegerField("Ordre d'impression", default=0)

    def __str__(self):
        return f"Élement {self.designation}"



class FICHE_SOUS_ELEMENT(models.Model):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
    element = models.ForeignKey(FICHE_ELEMENT, on_delete=models.CASCADE, 
            verbose_name="Élement concerné")
    designation = models.CharField("Désignation",max_length=50)
    description = models.TextField("Description", null=True, blank=True)

    def __str__(self):
        return f"Élement {self.designation}"



class FICHE_DESCRIPTION_LOCATION(RattacheAUneAgence):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
    bien = models.ForeignKey(FICHE_BIEN_LOCATIVE_locat, on_delete=models.CASCADE)
    element = models.ManyToManyField(FICHE_ELEMENT,
            verbose_name="Liste des élements") #une description de bien concerne plusieurs élements
    user = models.ForeignKey(User, on_delete=models.CASCADE, 
            verbose_name="Autheur", db_index=True)

    def __str__(self):
        return "Fiche de description du bien {0}".format(
            self.bien
        )




class FICHE_REDACTION_ETAT_LIEUX(models.Model):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
    CHOICES = (
        ('entrée', 'Entrée'),
        ('sortie', 'Sortie')
    )
    
    type_etat_lieux = models.CharField(max_length=50, 
            choices=CHOICES, default='entrée')
    date = models.DateField()
    autres_infos = models.TextField("Autres infos")
    bail = models.ForeignKey(FICHE_CONTRAT_BAIL_locat, 
            on_delete=models.CASCADE)
    description_location = models.ForeignKey(FICHE_DESCRIPTION_LOCATION, 
            on_delete=models.CASCADE)

    def __str__(self):
        return "Rédaction état des lieux -- {0}".format(
            self.bail
        )



