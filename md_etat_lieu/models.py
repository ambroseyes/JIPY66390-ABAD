from django.db import models
from django.contrib.auth.models import User

from md_locative.models import FICHE_BIEN_LOCATIVE_locat, FICHE_CONTRAT_BAIL_locat
from core.models import FichierControle, RattacheAUneAgence
import uuid
from pathlib import Path

from md_GED.storage import stockage_prive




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





# ---------------------------------------------------------------------------------------------------------------------------------
# INV-11 : état des lieux opérationnel. Les modèles ci-dessus (référentiel d'éléments, rédaction historique) sont conservés tels quels.
# ---------------------------------------------------------------------------------------------------------------------------------
class EtatDesLieux(RattacheAUneAgence):
    """Un état des lieux d'un bail, à l'entrée ou à la sortie (un de chaque au plus). Brouillon modifiable, puis validé : le constat ne change plus.

    Aucune valeur n'est constatée automatiquement : une pièce reste « à constater » tant qu'une personne n'a pas saisi son état.
    """
    ENTREE, SORTIE = "entree", "sortie"
    TYPES = [(ENTREE, "Entrée"), (SORTIE, "Sortie")]
    BROUILLON, VALIDE = "brouillon", "valide"
    ETATS = [(BROUILLON, "Brouillon"), (VALIDE, "Validé")]

    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name="etats_des_lieux", editable=False, verbose_name="Ouvert par")
    bail = models.ForeignKey(FICHE_CONTRAT_BAIL_locat, on_delete=models.PROTECT, related_name="etats_des_lieux", verbose_name="Bail")
    type = models.CharField("Type", max_length=10, choices=TYPES)
    date_constat = models.DateField("Date du constat")
    etat = models.CharField("État du document", max_length=10, choices=ETATS, default=BROUILLON, editable=False)
    valide_le = models.DateTimeField(null=True, blank=True, editable=False)
    valide_par = models.ForeignKey(User, on_delete=models.PROTECT, null=True, blank=True, related_name="+", editable=False)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["bail", "type"]
        constraints = [models.UniqueConstraint(fields=["bail", "type"], name="etat_des_lieux_un_par_type_et_bail")]

    def __str__(self):
        return f"État des lieux d'{self.get_type_display().lower()} — {self.bail}"


class PieceEtatDesLieux(models.Model):
    A_CONSTATER, BON, USAGE, DEGRADE, HORS_SERVICE = "", "bon", "usage", "degrade", "hors_service"
    CONSTATS = [(A_CONSTATER, "À constater"), (BON, "Bon état"), (USAGE, "Usure normale"), (DEGRADE, "Dégradé"), (HORS_SERVICE, "Hors service")]

    edl = models.ForeignKey(EtatDesLieux, on_delete=models.CASCADE, related_name="pieces")
    nom = models.CharField("Pièce ou élément", max_length=80)
    ordre = models.PositiveIntegerField(default=0)
    constat = models.CharField("Constat", max_length=12, choices=CONSTATS, blank=True, default=A_CONSTATER)
    observation = models.TextField("Observations", blank=True, default="")

    class Meta:
        ordering = ["ordre", "pk"]
        constraints = [models.UniqueConstraint(fields=["edl", "nom"], name="piece_etat_des_lieux_nom_unique")]

    def __str__(self):
        return self.nom


def chemin_photo(instance, nom):
    """Nom opaque, rangé par agence : le nom d'origine n'est jamais conservé dans le chemin."""
    return f"etats_des_lieux/{instance.piece.edl.organisation_id or 0}/{uuid.uuid4().hex}{Path(nom).suffix.lower()}"


class PhotoEtatDesLieux(FichierControle):
    """Photo PRIVÉE d'une pièce (stockage hors média public) ; jamais servie sans contrôle d'agence."""
    piece = models.ForeignKey(PieceEtatDesLieux, on_delete=models.CASCADE, related_name="photos")
    fichier = models.FileField(storage=stockage_prive, upload_to=chemin_photo)
    format = models.CharField(max_length=10)
    taille = models.PositiveIntegerField()
    empreinte = models.CharField(max_length=64)
    ajoutee_par = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["cree_le", "pk"]
        constraints = [models.UniqueConstraint(fields=["piece", "empreinte"], name="photo_etat_des_lieux_unique_par_piece")]


class ReserveEtatDesLieux(models.Model):
    """Réserve contradictoire sur une pièce : ce que l'agence, le locataire ou le propriétaire conteste. Elle ne modifie JAMAIS le constat."""
    AGENCE, LOCATAIRE, PROPRIETAIRE = "agence", "locataire", "proprietaire"
    AUTEURS = [(AGENCE, "Agence"), (LOCATAIRE, "Locataire"), (PROPRIETAIRE, "Propriétaire")]
    OUVERTE, LEVEE = "ouverte", "levee"
    STATUTS = [(OUVERTE, "Ouverte"), (LEVEE, "Levée")]

    piece = models.ForeignKey(PieceEtatDesLieux, on_delete=models.CASCADE, related_name="reserves")
    auteur_role = models.CharField("Formulée par", max_length=12, choices=AUTEURS)
    texte = models.TextField("Réserve")
    statut = models.CharField(max_length=8, choices=STATUTS, default=OUVERTE)
    motif_levee = models.CharField("Motif de la levée", max_length=300, blank=True, default="")
    enregistree_par = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    cree_le = models.DateTimeField(auto_now_add=True)
    levee_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["cree_le", "pk"]
