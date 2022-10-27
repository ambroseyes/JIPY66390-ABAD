
from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import PasswordResetForm, SetPasswordForm

from accounts.models import EntrepriseUserImmo, EtablissementUserImmo, UserImmoNoPro



class LoginForm(forms.Form):
    email = forms.CharField(
        label="E-mail", 
        widget=forms.EmailInput(
            attrs={'placeholder': 'Entrez votre email'}
        )
    )
    password = forms.CharField(
        label="Mot de passe", 
        widget=forms.PasswordInput(
            attrs={'placeholder': 'Entrez votre mot de passe'}
        )
    )

class UserPasswordResetForm(PasswordResetForm):
    def __init__(self, *args, **kwargs):
        super(UserPasswordResetForm, self).__init__(*args, **kwargs)
    email = forms.CharField(
        label="E-mail", 
        widget=forms.EmailInput(
            attrs={'placeholder': 'Entrez votre email'}
        )
    )


class UserPasswordConfirmForm(SetPasswordForm):
    new_password1 = forms.CharField( 
        widget=forms.PasswordInput(
            attrs={'placeholder': 'Entrez votre nouveau mot de passe'}
        )
    )

    new_password2 = forms.CharField(
        widget=forms.PasswordInput(
            attrs={'placeholder': 'Confirmer votre mot de passe'}
        )
    )

    class Meta:
        model = get_user_model()
        fields = ['new_password1', 'new_password2']



class UserEntrepriseForm(forms.ModelForm):
    email = forms.CharField(label="E-mail", widget=forms.EmailInput)
    password = forms.CharField(label="Mot de passe",widget=forms.PasswordInput)
    password2 = forms.CharField(label='Confirmer le mot de passe')
    class Meta:
        model = EntrepriseUserImmo
        fields = ['numero_siret', 'nom_entreprise', 'nom_representant',
                'numero_tva_entrep', 'fax_entrep', 'numero_tel1', 'numero_tel2',
                'email', 'password', 'password2', 'adresse', 'cplt_adresse']
        

    def clean_password2(self):
        cd = self.cleaned_data
        if cd['password'] != cd['password2']:
            raise forms.ValidationError('Les deux mots de passe ne correspondent pas')
        return cd['password2']



class UserEtablissementForm(forms.ModelForm):
    password2 = forms.CharField(label='Confirmer le mot de passe',
                                widget=forms.PasswordInput)
    class Meta:
        model = EtablissementUserImmo
        fields = ['numero_siren', 'nom_etabl', 'nom_representant_etabl',
                'numero_tva_etabl', 'fax_etabl', 'numero_tel1', 'numero_tel2',
                'email', 'password', 'password2', 'adresse', 'cplt_adresse']

    def clean_password2(self):
        cd = self.cleaned_data
        if cd['password'] != cd['password2']:
            raise forms.ValidationError('Mot de passe non correspondant')
        return cd['password2']


class UserParticularForm(forms.ModelForm):
    password2 = forms.CharField(label='Confirmer le mot de passe',
                                widget=forms.PasswordInput)
    class Meta:
        model = UserImmoNoPro
        fields = ['nom_complet', 'code_postal', 'numero_tel1', 'numero_tel2',
                'email', 'password', 'password2', 'adresse', 'cplt_adresse']

    def clean_password2(self):
        cd = self.cleaned_data
        if cd['password'] != cd['password2']:
            raise forms.ValidationError('Mot de passe non correspondant')
        return cd['password2']