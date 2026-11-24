from django import forms
from core.scope import utilisateurs_du_perimetre
from accounts.utility.per_account_unique import PerAccountUniqueMixin
from md_cptable.models import FICHE_COMPTE_COMPTABLE
from md_locative.models import FICHE_PROPRIETAIRE_locat
from md_finance.models import FICHE_ECHEANCE, FICHE_PRET_IMMOBILIER



class CalculPretForm(forms.Form):
    montant = forms.CharField(label="Montant du prêt (en €)", widget=forms.NumberInput)
    taux = forms.CharField(label="Taux d'intérêt (en %)", widget=forms.NumberInput)
    nb_mois = forms.CharField(label="Nombre de mois", widget=forms.NumberInput)
    echeance_1er = forms.CharField(label="Première échéance", widget=forms.DateInput)



class PretImmoForm(PerAccountUniqueMixin, forms.ModelForm):
    per_account_unique = ('code', 'designation')

    date_pret = forms.DateField(label="Date du prêt", 
        widget=forms.TextInput(attrs={'type':'date'}))

    class Meta:
        model = FICHE_PRET_IMMOBILIER
        fields = ['proprio', 'code','designation',
                    'montant', 'date_pret', 'taux_interet',
                    'duree_pret','cpt_comptable_capital',
                    'cpt_comptable_interet',
                    'cpt_comptable_frais', 'cpt_comptable_assur_empr'
                ]

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, user=user, **kwargs)
        # Sans compte connecté, aucun choix : jamais les objets de tous les comptes (SEC-02).
        accounts = FICHE_COMPTE_COMPTABLE.objects.filter(classe_comptable__user__in=utilisateurs_du_perimetre(user))
        owners = FICHE_PROPRIETAIRE_locat.objects.filter(user__in=utilisateurs_du_perimetre(user))
        self.fields['proprio'].queryset = owners if user is not None else owners.none()
        for name in ('cpt_comptable_capital', 'cpt_comptable_interet',
                     'cpt_comptable_frais', 'cpt_comptable_assur_empr'):
            self.fields[name].queryset = accounts if user is not None else accounts.none()


class EcheanceForm(forms.ModelForm):
    date_echeance = forms.DateField(label="Date d'écheance", 
        widget=forms.TextInput(attrs={'type':'date'}))

    class Meta:
        model = FICHE_ECHEANCE
        fields = ['numero_echeance','date_echeance', 
                    'capital','interet','assurance',
                    'echeance', 'capital_restant'
                ]

class UpdateForm(forms.ModelForm):
    date_echeance = forms.DateField(label="Date d'écheance", 
        widget=forms.TextInput(attrs={'type':'date'}))

    class Meta:
        model = FICHE_ECHEANCE
        fields = ['pret_immo', 'numero_echeance','date_echeance', 
                    'capital','interet','assurance',
                    'echeance', 'capital_restant', 'is_regle'
                ]

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        # Sans compte connecté, aucun choix : jamais les objets de tous les comptes (SEC-02).
        loans = FICHE_PRET_IMMOBILIER.objects.filter(user__in=utilisateurs_du_perimetre(user))
        self.fields['pret_immo'].queryset = loans if user is not None else loans.none()
