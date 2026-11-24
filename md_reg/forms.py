"""Formulaires du registre des mandats et des propriétaires."""
from django import forms
from core.scope import utilisateurs_du_perimetre

from md_locative.models import FICHE_PROPRIETAIRE_locat
from md_reg.models import FICHE_AUTRE_INFOS, FICHE_PROJET_MANDAT


def appliquer_les_styles(form):
    """Classes CSS de la charte : un champ de saisie ou une case à cocher."""
    for field in form.fields.values():
        field.widget.attrs["class"] = "case" if isinstance(field.widget, forms.CheckboxInput) else "champ"


class ProprietaireForm(forms.ModelForm):
    class Meta:
        model = FICHE_PROPRIETAIRE_locat
        fields = ["name", "email", "adress"]
        labels = {"name": "Nom du propriétaire", "email": "Adresse e-mail", "adress": "Adresse"}
        widgets = {"adress": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        appliquer_les_styles(self)

    def clean_email(self):
        email = self.cleaned_data["email"].strip()
        doublons = FICHE_PROPRIETAIRE_locat.objects.filter(user__in=utilisateurs_du_perimetre(self.user), email__iexact=email)
        if self.user is not None and doublons.exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("Vous avez déjà un propriétaire avec cette adresse e-mail.")
        return email


class MandatBaseForm(forms.ModelForm):
    date_deb = forms.DateField(label="Date de début", widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))
    date_fin = forms.DateField(label="Date de fin", widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))

    class Meta:
        model = FICHE_PROJET_MANDAT
        fields = ["numero_projet_mandat", "proprio_mandat", "date_deb", "date_fin", "observations"]
        labels = {"numero_projet_mandat": "Numéro", "proprio_mandat": "Propriétaire / mandant",
                  "observations": "Observations"}
        help_texts = {"numero_projet_mandat": "Ce numéro doit être unique dans votre registre.",
                      "proprio_mandat": "", "observations": ""}
        widgets = {"observations": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        owners = FICHE_PROPRIETAIRE_locat.objects.filter(user__in=utilisateurs_du_perimetre(user)).order_by("name") if user is not None \
            else FICHE_PROPRIETAIRE_locat.objects.none()
        self.fields["proprio_mandat"].queryset = owners
        self.fields["proprio_mandat"].empty_label = "Choisir un propriétaire"
        appliquer_les_styles(self)

    def clean_numero_projet_mandat(self):
        numero = self.cleaned_data["numero_projet_mandat"].strip()
        doublons = FICHE_PROJET_MANDAT.objects.filter(user__in=utilisateurs_du_perimetre(self.user), numero_projet_mandat=numero)
        if self.user is not None and doublons.exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("Ce numéro est déjà utilisé dans votre registre.")
        return numero

    def clean(self):
        cleaned = super().clean()
        debut, fin = cleaned.get("date_deb"), cleaned.get("date_fin")
        if debut and fin and fin < debut:
            self.add_error("date_fin", "La date de fin doit être postérieure ou égale à la date de début.")
        return cleaned


class MandatForm(MandatBaseForm):
    """Mandat de gestion."""


class ProjetMandatForm(MandatBaseForm):
    """Projet de mandat, à transformer plus tard en mandat."""


class AutreInfosForm(forms.ModelForm):
    class Meta:
        model = FICHE_AUTRE_INFOS
        fields = [
            "depot_garantie_conserv", "provision_charge", "type_bail", "mandataire_rech_loc", "taux_ht",
            "base_calcul", "taux_tva", "honoraire_ht_rech_locat", "honoraire_ht_etat_lieu", "superficie", "zone",
        ]
        labels = {
            "depot_garantie_conserv": "Dépôt de garantie",
            "provision_charge": "Provision pour charges",
            "mandataire_rech_loc": "Mandataire de recherche du locataire",
            "type_bail": "Type de bail concerné",
        }
        widgets = {
            "depot_garantie_conserv": forms.CheckboxInput(),
            "provision_charge": forms.CheckboxInput(),
            "mandataire_rech_loc": forms.CheckboxInput(),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["type_bail"].empty_label = "Non précisé"
        appliquer_les_styles(self)
