from django import forms
from core.scope import utilisateurs_du_perimetre
from accounts.utility.per_account_unique import PerAccountUniqueMixin


from md_locative.models import FICHE_PROPRIETAIRE_locat
from md_reg.forms import appliquer_les_styles
from md_travaux.models import FICHE_DOSSIER_TRAVAUX




class DossierTravauxForm(PerAccountUniqueMixin, forms.ModelForm):
    per_account_unique = ('reference_travaux', 'designation')

    date_deb = forms.DateField(label="Date de début", 
        widget=forms.TextInput(attrs={'type':'date'}))
    date_fin = forms.DateField(label="Date de fin", 
        widget=forms.TextInput(attrs={'type':'date'}))

    class Meta:
        model = FICHE_DOSSIER_TRAVAUX
        fields = [
            'reference_travaux', 'designation',
            'date_deb', 'date_fin', 'fin_travaux',
            'statut', 'type_travaux', 'proprietaire', 'location',
            'bien', 'description_travaux', 'infos_en_indisp_cplt'
        ]
    
    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, user=user, **kwargs)
        appliquer_les_styles(self)
        # Sans compte connecté, aucun choix : jamais les propriétaires de tous les comptes (SEC-02).
        # location, bien et type_travaux n'ont pas de propriétaire en base : voir D3.
        owners = FICHE_PROPRIETAIRE_locat.objects.filter(user__in=utilisateurs_du_perimetre(user))
        self.fields['proprietaire'].queryset = owners if user is not None else owners.none()

    def clean_date_fin(self):
        date_deb = self.cleaned_data.get("date_deb")
        date_fin = self.cleaned_data["date_fin"]
        # Date de début absente ou invalide : son propre message d'erreur suffit, rien à comparer.
        if date_deb is not None and date_deb > date_fin:
            raise forms.ValidationError("La date de fin doit etre supérieur ou égale à la date de début")
        
        return date_fin






















