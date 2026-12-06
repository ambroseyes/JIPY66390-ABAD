from django import forms
from django.core.exceptions import ValidationError

from core.mot_de_passe import aide_nouveau_mot_de_passe
from core.invitations import adresse_deja_utilisee, normaliser
from core.models import INVITABLE_ROLES, Role


class InvitationForm(forms.Form):
    email = forms.EmailField(label="Adresse e-mail de la personne invitée", max_length=254)
    role = forms.ChoiceField(label="Rôle", choices=[(r.value, r.label) for r in INVITABLE_ROLES])

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "champ"        # style de la charte : hauteur de 44 px, lisible en mode sombre

    def clean_email(self):
        email = normaliser(self.cleaned_data["email"])
        if adresse_deja_utilisee(email):
            raise ValidationError("Cette adresse a déjà un compte : une personne n'appartient qu'à une seule agence.")
        return email


class AcceptationForm(forms.Form):
    prenom = forms.CharField(label="Prénom", max_length=150, widget=forms.TextInput(attrs={"autocomplete": "given-name"}))
    mot_de_passe = forms.CharField(label="Choisissez votre mot de passe", strip=False,
                                   help_text=aide_nouveau_mot_de_passe(),
                                   widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))
    confirmation = forms.CharField(label="Confirmez le mot de passe", strip=False,
                                   widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "champ"

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("mot_de_passe") and cleaned.get("confirmation") \
                and cleaned["mot_de_passe"] != cleaned["confirmation"]:
            self.add_error("confirmation", "Les deux mots de passe ne correspondent pas.")
        return cleaned


class RoleForm(forms.Form):
    role = forms.ChoiceField(label="Rôle", choices=Role.choices)

