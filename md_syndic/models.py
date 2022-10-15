from django.db import models



class FICHE_COPROPRIETAIRE(models.Model):
    name = models.CharField("Nom du copropriétaire", max_length=200)

    def __str__(self):
        return self.name



class FICHE_COPROPRIETE(models.Model):
    name = models.CharField("Nom du copropriétaire", max_length=200)

    def __str__(self):
        return self.name




