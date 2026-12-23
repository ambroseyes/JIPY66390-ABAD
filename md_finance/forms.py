from decimal import Decimal

from django import forms
from core.scope import fiches_de_l_agence
from accounts.utility.per_account_unique import PerAccountUniqueMixin
from md_cptable.models import FICHE_CLASSE_COMPTABLE, FICHE_COMPTE_COMPTABLE
from md_locative.models import FICHE_PROPRIETAIRE_locat
from core.lecture_valeurs import lire_montant_positif_ou_nul, lire_taux
from md_finance.lecture_duree import lire_duree_en_mois
from md_finance.models import FICHE_ECHEANCE, FICHE_PRET_IMMOBILIER
from md_finance.simulation import DUREE_MAXIMALE, simuler_pret
from md_reg.forms import appliquer_les_styles



MESSAGE_NUMERO_PRIS = "Ce numéro d'échéance existe déjà pour ce prêt."
MESSAGE_DUREE = "Saisissez une durée en mois entiers, de 1 à 600 (« 240 », « 24mois » ou « 5ans » sont acceptés ; pas de jours)."
MESSAGE_TAUX = "Saisissez un taux en pourcentage, de 0 à 100, avec au plus trois décimales, par exemple 2,5."


def numero_deja_pris(pret, numero, exclure_pk=None):
    """Vrai si ce numéro est déjà utilisé dans CE prêt (jamais dans les autres : le n° 1 existe dans chaque prêt)."""
    if pret is None or numero is None:
        return False
    return FICHE_ECHEANCE.objects.filter(pret_immo=pret, numero_echeance=numero).exclude(pk=exclure_pk).exists()


MESSAGE_MONTANT_SIMULATION = "Saisissez un montant en euros, avec au plus deux décimales, par exemple 150000 ou 152 500,50."


class CalculPretForm(forms.Form):
    """Paramètres de la simulation d'un prêt (soumis en GET : rien n'est enregistré). Le résultat est calculé par `md_finance.simulation`."""
    montant = forms.CharField(label="Montant du prêt (en €)", widget=forms.TextInput(attrs={"inputmode": "decimal", "autocomplete": "off"}))
    taux = forms.CharField(label="Taux d'intérêt annuel (en %)", widget=forms.TextInput(attrs={"inputmode": "decimal", "autocomplete": "off"}))
    nb_mois = forms.IntegerField(label="Durée (en mois)", min_value=1, max_value=DUREE_MAXIMALE,
                                 error_messages={"invalid": "Saisissez un nombre entier de mois, par exemple 240."},
                                 widget=forms.TextInput(attrs={"inputmode": "numeric", "autocomplete": "off"}))
    echeance_1er = forms.DateField(label="Date de la première échéance", widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
                                   error_messages={"invalid": "Saisissez une date valide."})

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.simulation = None
        appliquer_les_styles(self)

    def clean_montant(self):
        try:
            montant = lire_montant_positif_ou_nul(self.cleaned_data["montant"])
        except ValueError:
            raise forms.ValidationError(MESSAGE_MONTANT_SIMULATION) from None
        if montant is None:
            raise forms.ValidationError(MESSAGE_MONTANT_SIMULATION)
        return montant

    def clean_taux(self):
        try:
            taux = lire_taux(self.cleaned_data["taux"])
        except ValueError:
            raise forms.ValidationError(MESSAGE_TAUX) from None
        if taux is None:
            raise forms.ValidationError(MESSAGE_TAUX)
        return taux

    def clean(self):
        donnees = super().clean()
        if not self.errors:
            try:
                self.simulation = simuler_pret(donnees["montant"], donnees["taux"], donnees["nb_mois"], donnees["echeance_1er"])
            except ValueError as erreur:        # montant nul, durée ou date hors bornes : le message ne reprend aucune valeur saisie
                raise forms.ValidationError(str(erreur)) from None
        return donnees


class PretImmoForm(PerAccountUniqueMixin, forms.ModelForm):
    per_account_unique = ('code', 'designation')

    # Saisie en texte (« 2,5 », « 2 % ») : la lecture est faite par la règle partagée avec la commande de contrôle et la migration.
    taux_interet = forms.CharField(label="Taux d'intérêt (en %)", help_text="exemple : 2,5")

    # Anciennes saisies (« 24mois », « 5ans ») toujours acceptées : la lecture est faite par la règle partagée avec la migration.
    duree_pret = forms.CharField(label="Durée du prêt (en mois)", help_text="exemple : 240, ou 20ans")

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

    def clean_duree_pret(self):
        try:
            return lire_duree_en_mois(self.cleaned_data.get("duree_pret"))
        except ValueError:
            raise forms.ValidationError(MESSAGE_DUREE) from None

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, user=user, **kwargs)
        # Sans compte connecté, aucun choix : jamais les objets de tous les comptes (SEC-02).
        accounts = FICHE_COMPTE_COMPTABLE.objects.filter(classe_comptable__in=fiches_de_l_agence(FICHE_CLASSE_COMPTABLE.objects.all(), user))
        owners = fiches_de_l_agence(FICHE_PROPRIETAIRE_locat.objects.all(), user)
        self.fields['proprio'].queryset = owners if user is not None else owners.none()
        for name in ('cpt_comptable_capital', 'cpt_comptable_interet',
                     'cpt_comptable_frais', 'cpt_comptable_assur_empr'):
            self.fields[name].queryset = accounts if user is not None else accounts.none()
        appliquer_les_styles(self)


TOTAL_MAXIMUM = Decimal("9999999.999")      # ce que la colonne (10 chiffres, 3 décimales) peut contenir


class TotalCalculeParLeServeur:
    """Le total d'une échéance de prêt est capital + intérêts + assurance, calculé ICI : une valeur postée (champ caché, JSON) ne le remplace jamais.

    Une valeur postée reste validée (format, négatif) mais n'est pas utilisée ; elle peut être omise.
    """

    def _preparer_total(self):
        self.fields["echeance"].required = False

    def _total_calcule(self, cleaned):
        postee = cleaned.get("echeance")
        if postee is not None and postee < 0:
            self.add_error("echeance", "Le montant ne peut pas être négatif.")
            return
        composants = [cleaned.get(nom) for nom in ("capital", "interet", "assurance")]
        if any(valeur is None for valeur in composants):
            return                    # une composante invalide porte déjà son message
        total = sum(composants, Decimal("0"))
        if total > TOTAL_MAXIMUM:
            self.add_error("echeance", "Le total (capital + intérêts + assurance) est trop grand.")
        else:
            cleaned["echeance"] = total


class EcheanceForm(TotalCalculeParLeServeur, forms.ModelForm):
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
        self._preparer_total()
        appliquer_les_styles(self)

    def clean(self):
        cleaned = super().clean()
        self._total_calcule(cleaned)
        return cleaned

    def clean_numero_echeance(self):
        numero = self.cleaned_data["numero_echeance"]
        if numero_deja_pris(self.pret, numero):
            raise forms.ValidationError(MESSAGE_NUMERO_PRIS)
        return numero

class UpdateForm(TotalCalculeParLeServeur, forms.ModelForm):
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
        loans = fiches_de_l_agence(FICHE_PRET_IMMOBILIER.objects.all(), user)
        self.fields['pret_immo'].queryset = loans if user is not None else loans.none()
        self._preparer_total()
        appliquer_les_styles(self)

    def clean(self):
        cleaned = super().clean()
        if numero_deja_pris(cleaned.get("pret_immo"), cleaned.get("numero_echeance"), exclure_pk=self.instance.pk):
            self.add_error("numero_echeance", MESSAGE_NUMERO_PRIS)
        self._total_calcule(cleaned)
        return cleaned
