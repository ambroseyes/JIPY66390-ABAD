"""Formulaires de la gestion locative."""
from django import forms

from core.scope import utilisateurs_du_perimetre
from md_locative.models import FICHE_LOCATAIRE_locat
from md_reg.forms import appliquer_les_styles


class LocataireForm(forms.ModelForm):
    class Meta:
        model = FICHE_LOCATAIRE_locat
        fields = ["name", "email", "telephone", "adress"]
        labels = {"name": "Nom du locataire", "email": "Adresse e-mail", "telephone": "Téléphone", "adress": "Adresse"}
        widgets = {"adress": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        appliquer_les_styles(self)

    def clean_email(self):
        """Facultative ; si elle est donnée, unique dans l'agence (sans tenir compte de la casse)."""
        email = (self.cleaned_data.get("email") or "").strip()
        if not email or self.user is None:
            return email
        doublons = FICHE_LOCATAIRE_locat.objects.filter(user__in=utilisateurs_du_perimetre(self.user), email__iexact=email)
        if doublons.exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("Un locataire de votre agence a déjà cette adresse e-mail.")
        return email
