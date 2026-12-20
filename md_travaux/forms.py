from django import forms
from django.db.models import Q
from core.scope import fiches_de_l_agence
from core.services import organisation_de
from accounts.utility.per_account_unique import PerAccountUniqueMixin


from md_locative.models import FICHE_BIEN_LOCATIVE_locat, FICHE_LOCATION_locat, FICHE_PROPRIETAIRE_locat
from md_reg.forms import appliquer_les_styles
from md_locative.forms import FormulaireDeReferentiel
from md_travaux.models import FICHE_DOSSIER_TRAVAUX, FICHE_TYPE_TRAVAUX




class TypeTravauxForm(FormulaireDeReferentiel):
    message_doublon = "Un type de travaux de votre agence porte déjà cette désignation."

    class Meta:
        model = FICHE_TYPE_TRAVAUX
        fields = ["designation"]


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
        owners = fiches_de_l_agence(FICHE_PROPRIETAIRE_locat.objects.all(), user)
        self.fields['proprietaire'].queryset = owners if user is not None else owners.none()
        # B : seulement les biens de l'agence.
        organisation = organisation_de(user) if user is not None else None
        biens = FICHE_BIEN_LOCATIVE_locat.objects.filter(Q(organisation=organisation) | Q(pk=self.instance.bien_id)) if organisation is not None else FICHE_BIEN_LOCATIVE_locat.objects.none()
        self.fields['bien'].queryset = biens        # la valeur déjà enregistrée reste proposée (bien resté sans agence par la reprise), sans exposer les autres
        for champ, modele, enregistre in (('type_travaux', FICHE_TYPE_TRAVAUX, self.instance.type_travaux_id), ('location', FICHE_LOCATION_locat, self.instance.location_id)):
            self.fields[champ].queryset = (modele.objects.filter(Q(organisation=organisation) | Q(pk=enregistre)) if organisation is not None else modele.objects.none())

    def clean_date_fin(self):
        date_deb = self.cleaned_data.get("date_deb")
        date_fin = self.cleaned_data["date_fin"]
        # Date de début absente ou invalide : son propre message d'erreur suffit, rien à comparer.
        if date_deb is not None and date_deb > date_fin:
            raise forms.ValidationError("La date de fin doit etre supérieur ou égale à la date de début")
        
        return date_fin






















