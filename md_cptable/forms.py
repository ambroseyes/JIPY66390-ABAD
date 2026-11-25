import re
from decimal import Decimal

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


MONTANT_OD = re.compile(r"\A\d{1,10}(?:[.,]\d{1,2})?\Z")
ESPACES_DE_MILLIERS = dict.fromkeys(map(ord, " \u00a0\u202f"))
MESSAGE_MONTANT = "Saisissez un montant positif avec au plus deux décimales, par exemple 1250,50."


def normaliser_montant(saisie):
    """Montant saisi (virgule ou point, espaces de milliers) -> texte canonique « 1250.50 » ; None si vide.

    Lève ValidationError pour tout ce qui n'est pas un montant strictement positif de 10 chiffres et 2 décimales au plus.
    """
    texte = (saisie or "").translate(ESPACES_DE_MILLIERS)
    if not texte:
        return None
    if not MONTANT_OD.match(texte):
        raise forms.ValidationError(MESSAGE_MONTANT)
    montant = Decimal(texte.replace(",", "."))
    if montant <= 0:
        raise forms.ValidationError(MESSAGE_MONTANT)
    return format(montant, "f")


class OperationDiverseForm(forms.ModelForm):

    class Meta:
        model = OPERATION_DIVERSE
        fields = [
                    'compte_cptable', 'proprio', 'module',
                    'journal', 'ref_piece', 'libelle', 'debit',
                    'credit', 'date_op',
                ]

    def clean_debit(self):
        return normaliser_montant(self.cleaned_data.get("debit"))

    def clean_credit(self):
        return normaliser_montant(self.cleaned_data.get("credit"))

    def clean(self):
        cleaned = super().clean()
        # Une erreur de format est déjà signalée sur le champ : n'ajouter que le défaut propre à la paire.
        if "debit" in cleaned and "credit" in cleaned:
            if cleaned["debit"] and cleaned["credit"]:
                self.add_error("credit", "Une opération porte un montant au débit ou au crédit, pas les deux.")
            elif not cleaned["debit"] and not cleaned["credit"]:
                self.add_error("debit", "Saisissez un montant au débit ou au crédit.")
        return cleaned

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






