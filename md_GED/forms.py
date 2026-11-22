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

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user is not None:
            # un utilisateur ne peut ranger un document que dans ses propres classeurs
            self.fields['classeur'].queryset = FICHE_CLASSEUR.objects.filter(user=user)





















