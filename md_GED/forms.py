from django import forms


from md_GED.models import FICHE_CLASSEUR, FICHE_DOCUMENT




class ClasseGDForm(forms.ModelForm):
    class Meta:
        model = FICHE_CLASSEUR
        fields = ['name',]



class DocumentGDForm(forms.ModelForm):
    class Meta:
        model = FICHE_DOCUMENT
        fields = [
            'classeur', 'name', 
            'fichier', 'document_interne',
            'bien', 'copropriete', 'proprietaire',
            'contact', 'bail', 'immeuble', 'autre_user'
        ]





















