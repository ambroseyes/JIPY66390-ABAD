import re

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import PasswordResetForm, SetPasswordForm
from django.contrib.auth.password_validation import validate_password
from django.db.models import Q

from accounts.models import EntrepriseUserImmo, EtablissementUserImmo, UserImmoNoPro
from core.mot_de_passe import aide_nouveau_mot_de_passe
from md_reg.forms import appliquer_les_styles

# Saisie assistée par le navigateur (WCAG 1.3.5) : le type d'information attendu pour chaque champ des pages d'accès.
AUTOCOMPLETE = {
    "prenom": "given-name", "nom": "family-name", "email": "email", "password": "new-password", "password2": "new-password",
    "numero_tel1": "tel", "numero_tel2": "tel", "code_postal": "postal-code", "adresse": "address-line1", "cplt_adresse": "address-line2",
    "nom_entreprise": "organization", "nom_etabl": "organization",
}


class HabillageAcces:
    """Style de la charte (champ, case) et attribut `autocomplete` de chaque champ, appliqués une fois le formulaire construit."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        appliquer_les_styles(self)
        for nom, valeur in AUTOCOMPLETE.items():
            if nom in self.fields:
                self.fields[nom].widget.attrs.setdefault("autocomplete", valeur)

User = get_user_model()

MESSAGE_ADRESSE_INDISPONIBLE = ("Cette adresse ne peut pas servir à créer un compte. Si elle est la vôtre, vous pouvez vous connecter "
                                "ou utiliser « Mot de passe oublié » depuis la page de connexion.")

class UserForm(forms.ModelForm):
    class Meta:
        model=User
        fields=['email', 'password']

    def clean_email(self):
        """L'adresse identifie un compte sans tenir compte de la casse : « Bob@x » n'est pas un autre compte que « bob@x » (audit identité)."""
        email = (self.cleaned_data.get("email") or "").strip()
        if email and User.objects.filter(Q(email__iexact=email) | Q(username__iexact=email)).exists():
            raise forms.ValidationError(MESSAGE_ADRESSE_INDISPONIBLE, code="unique")
        return email

class LoginForm(HabillageAcces, forms.Form):
    email = forms.CharField(
        label="E-mail", 
        widget=forms.EmailInput(
            attrs={'placeholder': 'Entrez votre email', 'autocomplete': 'username'}
        )
    )
    password = forms.CharField(
        label="Mot de passe", 
        widget=forms.PasswordInput(
            attrs={'placeholder': 'Entrez votre mot de passe', 'autocomplete': 'current-password'}
        )
    )


class UserPasswordResetForm(HabillageAcces, PasswordResetForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
    email = forms.CharField(
        label="E-mail", 
        widget=forms.EmailInput(
            attrs={'placeholder': 'Entrez votre email'}
        )
    )


class UserPasswordConfirmForm(HabillageAcces, SetPasswordForm):
    new_password1 = forms.CharField(
        label="Nouveau mot de passe",
        help_text=aide_nouveau_mot_de_passe(),
        widget=forms.PasswordInput(
            attrs={'placeholder': 'Entrez votre nouveau mot de passe', 'autocomplete': 'new-password'}
        )
    )

    new_password2 = forms.CharField(
        label="Confirmation du mot de passe",
        widget=forms.PasswordInput(
            attrs={'placeholder': 'Confirmer votre mot de passe', 'autocomplete': 'new-password'}
        )
    )

    class Meta:
        model = get_user_model()
        fields = ['new_password1', 'new_password2']



class UserEntrepriseForm(HabillageAcces, forms.ModelForm):
    # Saisie plus large que 14 caractères : le SIRET se note souvent « 123 456 789 00012 » ; les espaces sont retirés
    # avant que le modèle ne contrôle les 14 chiffres et l'unicité.
    numero_siret = forms.CharField(label="Numéro de siret", max_length=30, help_text="14 chiffres")

    def clean_numero_siret(self):
        return re.sub(r"[ \u00a0\u202f]", "", self.cleaned_data["numero_siret"])

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['cplt_adresse'].widget.attrs.update({
            'rows':5,
            'cols':5,
        })

    email = forms.CharField(
        max_length=150,  # l'adresse sert de nom d'utilisateur (150 caractères au plus)
        label="E-mail", 
        widget=forms.EmailInput(
            attrs={
                'placeholder':'Votre adresse email'
            }
        )
    )
    password = forms.CharField(
        label="Mot de passe",
        widget=forms.PasswordInput(
            attrs={
                'placeholder':'Votre mot de passe'
            }
        )
    )
    password2 = forms.CharField(
        label='Confirmer le mot de passe',
        widget=forms.PasswordInput(
            attrs={
                'placeholder':'Confirmer votre mot de passe'
            }
        )
    )


    class Meta:
        model = EntrepriseUserImmo
        fields = [
                'numero_siret', 'nom_entreprise', 
                'nom_representant', 'numero_tva_entrep', 
                'fax_entrep', 'email_entrep', 
                'numero_tel1', 'numero_tel2',
                'email', 'password', 'password2', 
                'code_postal', 'adresse', 'cplt_adresse',
            ]
        

    def clean_password2(self):
        cd = self.cleaned_data
        if cd['password'] != cd['password2']:
            raise forms.ValidationError('Les deux mots de passe ne correspondent pas')
        validate_password(cd['password2'])
        return cd['password2']


class UserParticularForm(HabillageAcces, forms.ModelForm):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['cplt_adresse'].widget.attrs.update({
            'rows':5,
            'cols':5,
        })

    email = forms.CharField(
        max_length=150,  # l'adresse sert de nom d'utilisateur (150 caractères au plus)
        label="E-mail", 
        widget=forms.EmailInput(
            attrs={
                'placeholder':'Votre adresse email'
            }
        )
    )
    password = forms.CharField(
        label="Mot de passe",
        widget=forms.PasswordInput(
            attrs={
                'placeholder':'Votre mot de passe'
            }
        )
    )
    password2 = forms.CharField(
        label='Confirmer le mot de passe',
        widget=forms.PasswordInput(
            attrs={
                'placeholder':'Confirmer votre mot de passe'
            }
        )
    )

    password2 = forms.CharField(
        label='Confirmer le mot de passe',
        widget=forms.PasswordInput(
            attrs={
                'placeholder':'Confirmer votre mot de passe'
            }
        )
    )


    class Meta:
        model = UserImmoNoPro
        fields = [
            'nom', 'prenom', 'email', 
            'password', 'password2', 
            'adresse', 'code_postal',
            'cplt_adresse', 'numero_tel1',
            'numero_tel2'
        ]
        

    def clean_password2(self):
        cd = self.cleaned_data
        if cd['password'] != cd['password2']:
            raise forms.ValidationError(
                'Les deux mots de passe ne correspondent pas'
            )
        validate_password(cd['password2'])
        return cd['password2']



class UserEtablissementForm(HabillageAcces, forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['cplt_adresse'].widget.attrs.update({
            'rows':5,
            'cols':5,
        })

    email = forms.CharField(
        max_length=150,  # l'adresse sert de nom d'utilisateur (150 caractères au plus)
        label="E-mail", 
        widget=forms.EmailInput(
            attrs={
                'placeholder':'Votre adresse email'
            }
        )
    )
    password = forms.CharField(
        label="Mot de passe",
        widget=forms.PasswordInput(
            attrs={
                'placeholder':'Votre mot de passe'
            }
        )
    )
    password2 = forms.CharField(
        label='Confirmer le mot de passe',
        widget=forms.PasswordInput(
            attrs={
                'placeholder':'Confirmer votre mot de passe'
            }
        )
    )
    
    class Meta:
        model = EtablissementUserImmo
        fields = [
            'numero_siren', 'nom_etabl', 
            'nom_representant_etabl',
            'numero_tva_etabl', 'fax_etabl', 
            'numero_tel1', 'numero_tel2',
            'email', 'password', 'password2', 
            'code_postal','adresse', 'cplt_adresse',
        ]

    def clean_password2(self):
        cd = self.cleaned_data
        if cd['password'] != cd['password2']:
            raise forms.ValidationError('Mot de passe non correspondant')
        validate_password(cd['password2'])
        return cd['password2']

