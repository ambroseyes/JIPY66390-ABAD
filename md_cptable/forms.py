from django import forms
from core.scope import utilisateurs_du_perimetre
from accounts.utility.per_account_unique import PerAccountUniqueMixin
from md_locative.models import FICHE_PROPRIETAIRE_locat
from md_cptable.models import FICHE_CLASSE_COMPTABLE, FICHE_COMPTE_COMPTABLE, FICHE_JOURNAL_COMPTABLE, FICHE_PAIEMENT_CARTE_BANCAIRE, FICHE_TYPE_COMPTABILITE, OPERATION_DIVERSE




class ClasseComptableForm(PerAccountUniqueMixin, forms.ModelForm):
    per_account_unique = ('designation',)


    class Meta:
        model = FICHE_CLASSE_COMPTABLE
        fields = ['designation',]


class CompteComptableForm(PerAccountUniqueMixin, forms.ModelForm):
    per_account_unique = ('code', 'designation')

    class Meta:
        model = FICHE_COMPTE_COMPTABLE
        fields = ['classe_comptable','code','designation',]

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, user=user, **kwargs)
        # Sans compte connecté, aucun choix : jamais les objets de tous les comptes (SEC-02).
        self.fields['classe_comptable'].queryset = (
            FICHE_CLASSE_COMPTABLE.objects.filter(user__in=utilisateurs_du_perimetre(user)) if user is not None
            else FICHE_CLASSE_COMPTABLE.objects.none()
        )


class TypeComptableForm(PerAccountUniqueMixin, forms.ModelForm):
    per_account_unique = ('designation',)


    class Meta:
        model = FICHE_TYPE_COMPTABILITE
        fields = ['designation',]


class JournalComptableForm(PerAccountUniqueMixin, forms.ModelForm):
    per_account_unique = ('code', 'designation')


    class Meta:
        model = FICHE_JOURNAL_COMPTABLE
        fields = ['code', 'designation',]


class PaiementBancaireAPIForm(forms.ModelForm):
    """La clé privée est en écriture seule : jamais renvoyée dans la page ; vide à la modification = conserver."""

    cle_privee = forms.CharField(
        label="Clé privée", max_length=200, strip=True,
        widget=forms.PasswordInput(render_value=False, attrs={"autocomplete": "new-password"}))

    class Meta:
        model = FICHE_PAIEMENT_CARTE_BANCAIRE
        fields = ['cle_public', 'cle_privee',]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            field = self.fields['cle_privee']
            field.required = False
            field.help_text = "Une clé est enregistrée. Laissez vide pour la conserver, ou saisissez-en une nouvelle."

    def clean_cle_privee(self):
        valeur = self.cleaned_data.get('cle_privee', '')
        if not valeur and self.instance.pk:
            return self.instance.cle_privee
        return valeur


class OperationDiverseForm(forms.ModelForm):

    class Meta:
        model = OPERATION_DIVERSE
        fields = [
                    'compte_cptable', 'proprio', 'module',
                    'journal', 'ref_piece', 'libelle', 'debit',
                    'credit', 'date_op',
                ]

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        # Sans compte connecté, aucun choix : jamais les objets de tous les comptes (SEC-02).
        mine = {
            'compte_cptable': FICHE_COMPTE_COMPTABLE.objects.filter(classe_comptable__user__in=utilisateurs_du_perimetre(user)),
            'proprio': FICHE_PROPRIETAIRE_locat.objects.filter(user__in=utilisateurs_du_perimetre(user)),
            'journal': FICHE_JOURNAL_COMPTABLE.objects.filter(user__in=utilisateurs_du_perimetre(user)),
        }
        for name, queryset in mine.items():
            self.fields[name].queryset = queryset if user is not None else queryset.none()






