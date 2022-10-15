from django import forms
from md_finance.models import FICHE_ECHEANCE, FICHE_PRET_IMMOBILIER



class CalculPretForm(forms.Form):
    montant = forms.CharField(label="Montant du prêt (en €)", widget=forms.NumberInput)
    taux = forms.CharField(label="Taux d'intérêt (en %)", widget=forms.NumberInput)
    nb_mois = forms.CharField(label="Nombre de mois", widget=forms.NumberInput)
    echeance_1er = forms.CharField(label="Première échéance", widget=forms.DateInput)



class PretImmoForm(forms.ModelForm):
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


