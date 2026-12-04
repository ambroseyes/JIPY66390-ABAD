from django import forms
from core.scope import utilisateurs_du_perimetre
from accounts.utility.per_account_unique import PerAccountUniqueMixin
from md_cptable.models import FICHE_COMPTE_COMPTABLE
from md_locative.models import FICHE_PROPRIETAIRE_locat
from core.lecture_valeurs import lire_taux
from md_finance.models import FICHE_ECHEANCE, FICHE_PRET_IMMOBILIER
from md_reg.forms import appliquer_les_styles



MESSAGE_NUMERO_PRIS = "Ce numéro d'échéance existe déjà pour ce prêt."
MESSAGE_TAUX = "Saisissez un taux en pourcentage, de 0 à 100, avec au plus trois décimales, par exemple 2,5."


def numero_deja_pris(pret, numero, exclure_pk=None):
    """Vrai si ce numéro est déjà utilisé dans CE prêt (jamais dans les autres : le n° 1 existe dans chaque prêt)."""
    if pret is None or numero is None:
        return False
    return FICHE_ECHEANCE.objects.filter(pret_immo=pret, numero_echeance=numero).exclude(pk=exclure_pk).exists()


class CalculPretForm(forms.Form):
    montant = forms.CharField(label="Montant du prêt (en €)", widget=forms.NumberInput)
    taux = forms.CharField(label="Taux d'intérêt (en %)", widget=forms.NumberInput)
    nb_mois = forms.CharField(label="Nombre de mois", widget=forms.NumberInput)
    echeance_1er = forms.CharField(label="Première échéance", widget=forms.DateInput)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        appliquer_les_styles(self)



class PretImmoForm(PerAccountUniqueMixin, forms.ModelForm):
    per_account_unique = ('code', 'designation')

    # Saisie en texte (« 2,5 », « 2 % ») : la lecture est faite par la règle partagée avec la commande de contrôle et la migration.
    taux_interet = forms.CharField(label="Taux d'intérêt (en %)", help_text="exemple : 2,5")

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

    def clean_taux_interet(self):
        # Le champ est obligatoire : une saisie vide est refusée avant d'arriver ici, `lire_taux` ne renvoie donc jamais None.
        try:
            return lire_taux(self.cleaned_data.get("taux_interet"))
        except ValueError:
            raise forms.ValidationError(MESSAGE_TAUX) from None

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, user=user, **kwargs)
        # Sans compte connecté, aucun choix : jamais les objets de tous les comptes (SEC-02).
        accounts = FICHE_COMPTE_COMPTABLE.objects.filter(classe_comptable__user__in=utilisateurs_du_perimetre(user))
        owners = FICHE_PROPRIETAIRE_locat.objects.filter(user__in=utilisateurs_du_perimetre(user))
        self.fields['proprio'].queryset = owners if user is not None else owners.none()
        for name in ('cpt_comptable_capital', 'cpt_comptable_interet',
                     'cpt_comptable_frais', 'cpt_comptable_assur_empr'):
            self.fields[name].queryset = accounts if user is not None else accounts.none()
        appliquer_les_styles(self)


class EcheanceForm(forms.ModelForm):
    date_echeance = forms.DateField(label="Date d'écheance", 
        widget=forms.TextInput(attrs={'type':'date'}))

    class Meta:
        model = FICHE_ECHEANCE
        fields = ['numero_echeance','date_echeance', 
                    'capital','interet','assurance',
                    'echeance', 'capital_restant'
                ]

    def __init__(self, *args, pret=None, **kwargs):
        super().__init__(*args, **kwargs)
        # Le prêt n'est pas un champ du formulaire : sans lui, Django ignorerait la contrainte (prêt, numéro)
        # et un doublon finirait en erreur 500.
        self.pret = pret
        appliquer_les_styles(self)

    def clean_numero_echeance(self):
        numero = self.cleaned_data["numero_echeance"]
        if numero_deja_pris(self.pret, numero):
            raise forms.ValidationError(MESSAGE_NUMERO_PRIS)
        return numero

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
        appliquer_les_styles(self)

    def clean(self):
        cleaned = super().clean()
        if numero_deja_pris(cleaned.get("pret_immo"), cleaned.get("numero_echeance"), exclure_pk=self.instance.pk):
            self.add_error("numero_echeance", MESSAGE_NUMERO_PRIS)
        return cleaned
