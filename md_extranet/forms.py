from pathlib import Path

from django import forms
from django.core.files.uploadedfile import UploadedFile
from accounts.utility.per_account_unique import PerAccountUniqueMixin


from core.controle_contenu import controler_contenu, controler_nom
from md_extranet.models import FICHE_EXTRANET
from md_extranet.telephone import MESSAGE, normaliser_telephone
from md_reg.forms import appliquer_les_styles




LOGO_LIMITE_OCTETS = 2 * 1024 * 1024  # 2 Mo
EXTENSIONS_LOGO_CONTROLEES = ("png", "jpg", "jpeg")  # les autres images (gif, webp…) restent vérifiées par Pillow seulement


class ExtranetForm(PerAccountUniqueMixin, forms.ModelForm):
    per_account_unique = ('nom_enseigne', 'tel', 'portable', 'email', 'site_web')

    # Saisie plus large que les 16 caractères stockés : « +33 6 12 34 56 78 » est normalisé avant le contrôle du modèle.
    tel = forms.CharField(label="Téléphone", max_length=40, help_text=MESSAGE)
    portable = forms.CharField(label="Portable", max_length=40, required=False, help_text=MESSAGE)

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, user=user, **kwargs)
        appliquer_les_styles(self)

    def clean_tel(self):
        return normaliser_telephone(self.cleaned_data["tel"])

    def clean_portable(self):
        saisi = self.cleaned_data.get("portable")
        return normaliser_telephone(saisi) if saisi else None  # facultatif : NULL, jamais un texte vide (contrainte d'unicité)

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
        if isinstance(logo, UploadedFile):
            controler_nom(logo.name)
            extension = Path(logo.name).suffix.lower().lstrip(".")
            if extension in EXTENSIONS_LOGO_CONTROLEES:
                controler_contenu(logo, extension)
        return logo
