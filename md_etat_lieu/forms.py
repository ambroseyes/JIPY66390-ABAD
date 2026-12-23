"""Formulaires de l'état des lieux (INV-11). Les règles restent dans `md_etat_lieu.service`."""
from pathlib import Path

from django import forms
from django.conf import settings

from core.controle_contenu import controler_contenu, controler_nom
from md_etat_lieu.models import EtatDesLieux, PieceEtatDesLieux, ReserveEtatDesLieux
from md_reg.forms import appliquer_les_styles


class _Styled(forms.Form):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        appliquer_les_styles(self)


class OuvertureForm(_Styled):
    type = forms.ChoiceField(label="Type", choices=EtatDesLieux.TYPES)
    date_constat = forms.DateField(label="Date du constat", widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"), input_formats=["%Y-%m-%d"])


class PieceForm(_Styled):
    constat = forms.ChoiceField(label="Constat", choices=PieceEtatDesLieux.CONSTATS, required=False)
    observation = forms.CharField(label="Observations", required=False, max_length=2000, widget=forms.Textarea(attrs={"rows": 3}))


EXTENSIONS_PHOTO = ("png", "jpg", "jpeg")


class PhotoForm(_Styled):
    photo = forms.FileField(label="Photo (PNG ou JPEG)", error_messages={"required": "Choisissez une photo."})

    def clean_photo(self):
        """La taille se contrôle sur `size` AVANT toute lecture en mémoire."""
        fichier = self.cleaned_data["photo"]
        controler_nom(fichier.name)
        if fichier.size > settings.GED_TAILLE_MAX_OCTETS:
            raise forms.ValidationError(f"Le fichier dépasse la taille maximale de {settings.GED_TAILLE_MAX_OCTETS // (1024 * 1024)} Mo.")
        extension = Path(fichier.name).suffix.lower().lstrip(".")
        if extension not in EXTENSIONS_PHOTO:
            raise forms.ValidationError("Une photo est au format PNG ou JPEG.")
        controler_contenu(fichier, extension)
        return fichier


class ReserveForm(_Styled):
    auteur_role = forms.ChoiceField(label="Formulée par", choices=ReserveEtatDesLieux.AUTEURS)
    texte = forms.CharField(label="Réserve", max_length=2000, widget=forms.Textarea(attrs={"rows": 3}))


class LeveeForm(_Styled):
    motif = forms.CharField(label="Motif de la levée", max_length=300)
