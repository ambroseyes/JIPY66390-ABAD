"""Formulaire d'ouverture d'un accès externe sur un bail (INV-16)."""
import uuid

from django import forms

from core.scope import fiches_de_l_agence
from md_GED.models import FICHE_DOCUMENT
from md_locative.models import AccesExterne
from md_reg.forms import appliquer_les_styles

DATE = forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")


class AccesExterneForm(forms.Form):
    cle = forms.CharField(widget=forms.HiddenInput, max_length=100, required=False)
    role = forms.ChoiceField(label="Rôle de la personne", choices=AccesExterne.ROLES)
    email = forms.EmailField(label="Adresse e-mail de la personne")
    periode_debut = forms.DateField(label="Échéances visibles à partir du (vide : sans limite)", required=False, widget=DATE, input_formats=["%Y-%m-%d"])
    periode_fin = forms.DateField(label="Échéances visibles jusqu'au (vide : sans limite)", required=False, widget=DATE, input_formats=["%Y-%m-%d"])
    validite_jours = forms.IntegerField(label="Validité du lien (jours)", min_value=1, max_value=365, initial=30)
    pieces = forms.ModelMultipleChoiceField(label="Documents ouverts", queryset=FICHE_DOCUMENT.objects.none(), required=False,
                                            widget=forms.CheckboxSelectMultiple)

    def __init__(self, *args, user=None, bail=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.bail = bail
        self.fields["cle"].initial = uuid.uuid4().hex
        self.fields["pieces"].queryset = fiches_de_l_agence(FICHE_DOCUMENT.objects.filter(bail=bail), user).order_by("name")
        appliquer_les_styles(self)
        self.fields["pieces"].widget.attrs["class"] = "case"

    def parametres(self):
        import datetime
        donnees = self.cleaned_data
        role = donnees["role"]
        partie = self.bail.locataire_id if role == AccesExterne.LOCATAIRE else self.bail.proprietaire_id
        return {"role": role, "partie_pk": partie, "email": donnees["email"], "periode": (donnees.get("periode_debut"), donnees.get("periode_fin")),
                "pieces": [p.pk for p in donnees["pieces"]], "validite": datetime.timedelta(days=donnees["validite_jours"])}
