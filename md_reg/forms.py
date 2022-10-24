from django import forms

from md_reg.models import FICHE_PROJET_MANDAT, FICHE_AUTRE_INFOS


class ProjetMandatForm(forms.ModelForm):
    date_deb = forms.DateField(label="Date de début", 
        widget=forms.TextInput(attrs={'type':'date'}))
    date_fin = forms.DateField(label="Date de fin", 
        widget=forms.TextInput(attrs={'type':'date'}))
    adress_mandat = forms.Textarea(attrs={'disabled':'disabled'})

    class Meta:
        model = FICHE_PROJET_MANDAT
        fields = ['numero_projet_mandat', 'proprio_mandat',
                'adress_mandat', 'date_deb', 'date_fin', 
                'observations']
    
    def clean_date_fin(self):
        date_deb = self.cleaned_data["date_deb"]
        date_fin = self.cleaned_data["date_fin"]
        if date_deb > date_fin:
            raise forms.ValidationError("La date de fin doit etre supérieur ou égale à celle de début")
        
        return date_fin


    def clean_proprio_mandat(self):
        try :
            proprio_mandat = self.cleaned_data["proprio_mandat"]
            return proprio_mandat
        except KeyError:
            raise forms.ValidationError("Sélectionner un propriétaire")
        

    def clean_adress_mandat(self):
        try :
            proprio_mandat = self.cleaned_data["proprio_mandat"]
            adress_mandat = self.cleaned_data["adress_mandat"]
            if proprio_mandat.adress != adress_mandat:
                raise forms.ValidationError("Adresse pas identique à celle du propriétaire sélectionner")
            return adress_mandat
        except KeyError:
            raise forms.ValidationError("")
        


class MandatForm(forms.ModelForm):
    date_deb = forms.DateField(label="Date de début", 
        widget=forms.TextInput(attrs={'type':'date'}))
    date_fin = forms.DateField(label="Date de fin", 
        widget=forms.TextInput(attrs={'type':'date'}))

    class Meta:
        model = FICHE_PROJET_MANDAT
        fields = ['proprio_mandat', 'adress_mandat','date_deb',
                    'date_fin', 'observations']
    
    def clean_date_fin(self):
        date_deb = self.cleaned_data["date_deb"]
        date_fin = self.cleaned_data["date_fin"]
        if date_deb > date_fin:
            raise forms.ValidationError("La date de fin doit etre supérieur à celle de début")
        
        return date_fin


    def clean_proprio_mandat(self):
        try :
            proprio_mandat = self.cleaned_data["proprio_mandat"]
            return proprio_mandat
        except KeyError:
            raise forms.ValidationError("Sélectionner un propriétaire")
        

    def clean_adress_mandat(self):
        try :
            proprio_mandat = self.cleaned_data["proprio_mandat"]
            adress_mandat = self.cleaned_data["adress_mandat"]
            if proprio_mandat.adress != adress_mandat:
                raise forms.ValidationError("Adresse pas identique à celle du propriétaire sélectionner")
            return adress_mandat
        except KeyError:
            raise forms.ValidationError("")


class AutreInfosForm(forms.ModelForm):
    class Meta:
        model = FICHE_AUTRE_INFOS
        fields = ['depot_garantie_conserv', 'provision_charge',
                'type_bail', 'mandataire_rech_loc', 'taux_ht', 'base_calcul',
                'taux_tva', 'honoraire_ht_rech_locat', 'honoraire_ht_etat_lieu', 
                'superficie', 'zone']





