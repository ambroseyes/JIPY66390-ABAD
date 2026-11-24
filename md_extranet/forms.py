from django import forms
from accounts.utility.per_account_unique import PerAccountUniqueMixin


from md_extranet.models import FICHE_EXTRANET




class ExtranetForm(PerAccountUniqueMixin, forms.ModelForm):
    per_account_unique = ('nom_enseigne', 'tel', 'portable', 'email', 'site_web')

    class Meta:
        model = FICHE_EXTRANET
        fields = [
            'nom_enseigne', 'adresse',
            'code_postal', 'ville', 'pays',
            'tel', 'portable', 'email', 'site_web',
            'presentation', 'image_logo'
        ]






















