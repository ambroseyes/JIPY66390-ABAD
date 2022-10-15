from django import forms
from md_cptable.models import FICHE_CLASSE_COMPTABLE, FICHE_COMPTE_COMPTABLE, FICHE_JOURNAL_COMPTABLE, FICHE_PAIEMENT_CARTE_BANCAIRE, FICHE_TYPE_COMPTABILITE, OPERATION_DIVERSE




class ClasseComptableForm(forms.ModelForm):

    class Meta:
        model = FICHE_CLASSE_COMPTABLE
        fields = ['designation',]


class CompteComptableForm(forms.ModelForm):

    class Meta:
        model = FICHE_COMPTE_COMPTABLE
        fields = ['classe_comptable','code','designation',]


class TypeComptableForm(forms.ModelForm):

    class Meta:
        model = FICHE_TYPE_COMPTABILITE
        fields = ['designation',]


class JournalComptableForm(forms.ModelForm):

    class Meta:
        model = FICHE_JOURNAL_COMPTABLE
        fields = ['code', 'designation',]


class PaiementBancaireAPIForm(forms.ModelForm):

    class Meta:
        model = FICHE_PAIEMENT_CARTE_BANCAIRE
        fields = ['cle_public', 'cle_privee',]


class OperationDiverseForm(forms.ModelForm):

    class Meta:
        model = OPERATION_DIVERSE
        fields = [
                    'compte_cptable', 'proprio', 'module',
                    'journal', 'ref_piece', 'libelle', 'debit',
                    'credit', 'date_op',
                ]






