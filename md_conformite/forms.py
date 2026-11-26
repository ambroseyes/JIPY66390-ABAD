"""Formulaires du suivi des échéances de conformité."""
import datetime

from django import forms
from django.utils import timezone

from accounts.utility.per_account_unique import PerAccountUniqueMixin
from md_conformite.models import EcheanceConformite
from md_GED.models import FICHE_DOCUMENT
from md_reg.forms import appliquer_les_styles

INTITULE_MAX = 200
NOTES_MAX = 2000
PLUS_ANCIENNE_EN_JOURS = 10 * 366   # une échéance saisie ne remonte pas plus loin que dix ans
PLUS_LOINTAINE_EN_JOURS = 10 * 366


def _date_plausible(date, au_plus_tard=None):
    aujourd_hui = timezone.localdate()
    if date < aujourd_hui - datetime.timedelta(days=PLUS_ANCIENNE_EN_JOURS):
        raise forms.ValidationError("Cette date est trop ancienne.")
    limite = au_plus_tard or aujourd_hui + datetime.timedelta(days=PLUS_LOINTAINE_EN_JOURS)
    if date > limite:
        raise forms.ValidationError("Cette date est trop lointaine." if au_plus_tard is None
                                    else "La date de réalisation ne peut pas être dans le futur.")
    return date


class EcheanceConformiteForm(forms.ModelForm):
    """Intitulé, échéance, notes. Le statut, le propriétaire et la date de réalisation ne se saisissent pas ici."""
    notes = forms.CharField(label="Notes", required=False, max_length=NOTES_MAX, widget=forms.Textarea(attrs={"rows": 4}))
    date_echeance = forms.DateField(label="Échéance", widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))

    class Meta:
        model = EcheanceConformite
        fields = ["intitule", "date_echeance", "notes"]
        labels = {"intitule": "Intitulé"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        appliquer_les_styles(self)

    def clean_date_echeance(self):
        return _date_plausible(self.cleaned_data["date_echeance"])


class RealisationForm(forms.Form):
    """Date à laquelle l'échéance a été faite (aujourd'hui si vide), jamais dans le futur."""
    date_realisation = forms.DateField(required=False)

    def clean_date_realisation(self):
        date = self.cleaned_data["date_realisation"] or timezone.localdate()
        return _date_plausible(date, au_plus_tard=timezone.localdate())


class PieceEcheanceForm(PerAccountUniqueMixin, forms.ModelForm):
    """Une pièce jointe : un nom et un fichier (mêmes types et taille que la GED). L'échéance et le compte viennent de la vue."""
    per_account_unique = ("name",)
    duplicate_message = "Un document de ce nom existe déjà dans votre agence."

    class Meta:
        model = FICHE_DOCUMENT
        fields = ["name", "fichier"]
        labels = {"name": "Nom de la pièce", "fichier": "Fichier"}
        widgets = {"fichier": forms.FileInput()}

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, user=user, **kwargs)
        self.fields["fichier"].help_text = "Types acceptés : pdf, images, Word, Excel, texte."
        appliquer_les_styles(self)
