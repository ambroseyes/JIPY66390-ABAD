from django import forms
from django.core.files.uploadedfile import UploadedFile
from accounts.utility.per_account_unique import PerAccountUniqueMixin


from md_extranet.models import FICHE_EXTRANET




LOGO_LIMITE_OCTETS = 2 * 1024 * 1024  # 2 Mo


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

    def clean_image_logo(self):
        """Un fichier ENVOYÉ ne dépasse pas 2 Mo (un logo déjà enregistré n'est pas relu : son fichier peut manquer)."""
        logo = self.cleaned_data.get("image_logo")
        if isinstance(logo, UploadedFile) and logo.size > LOGO_LIMITE_OCTETS:
            raise forms.ValidationError("Le logo ne doit pas dépasser 2 Mo.")
        return logo
