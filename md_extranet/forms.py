from django import forms


from md_extranet.models import FICHE_EXTRANET




class ExtranetForm(forms.ModelForm):
    class Meta:
        model = FICHE_EXTRANET
        fields = [
            'nom_enseigne', 'adresse',
            'code_postal', 'ville', 'pays',
            'tel', 'portable', 'email', 'site_web',
            'presentation', 'image_logo'
        ]






















