from django.db import models



class FICHE_COPROPRIETAIRE(models.Model):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
    name = models.CharField("Nom du copropriétaire", max_length=200)

    def __str__(self):
        return self.name



class FICHE_COPROPRIETE(models.Model):  # noqa: N801 - nom historique de modèle : tables, migrations et références en dépendent
    name = models.CharField("Nom du copropriétaire", max_length=200)

    def __str__(self):
        return self.name




