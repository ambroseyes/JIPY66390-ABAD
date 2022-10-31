
from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import PasswordResetForm, SetPasswordForm
from phonenumber_field.formfields import PhoneNumberField
from phonenumber_field.widgets import PhoneNumberPrefixWidget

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
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['cplt_adresse'].widget.attrs.update({
            'rows':5,
            'cols':5,
        })

    email = forms.CharField(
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

    numero_tel1 = PhoneNumberField(
        label='Numéro de télephone',
        region="FR",
        help_text='Votre numéro de télephone',
        widget=PhoneNumberPrefixWidget(
            initial="FR",
        ),

    )

    numero_tel2 = PhoneNumberField(
        label='Numéro portable',
        region="FR",
        help_text='Votre numéro portable',
        widget=PhoneNumberPrefixWidget(
            initial="FR",
        ),
    )

    class Meta:
        model = EntrepriseUserImmo
        fields = [
                'numero_siret', 'nom_entreprise', 
                'nom_representant', 'numero_tva_entrep', 
                'fax_entrep', 'email_entrep', 
                'numero_tel1', 'numero_tel2',
                'email', 'password', 'password2', 
                'code_postal', 'adresse', 'cplt_adresse'
            ]
        

    def clean_password2(self):
        cd = self.cleaned_data
        if cd['password'] != cd['password2']:
            raise forms.ValidationError('Les deux mots de passe ne correspondent pas')
        return cd['password2']


class UserParticularForm(forms.ModelForm):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['cplt_adresse'].widget.attrs.update({
            'rows':5,
            'cols':5,
        })

    email = forms.CharField(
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

    numero_tel1 = PhoneNumberField(
        label='Numéro de télephone',
        region="FR",
        help_text='Votre numéro de télephone',
        widget=PhoneNumberPrefixWidget(
            initial="FR",
        ),

    )

    numero_tel2 = PhoneNumberField(
        label='Numéro portable',
        region="FR",
        help_text='Votre numéro portable',
        widget=PhoneNumberPrefixWidget(
            initial="FR",
        ),
    )

    class Meta:
        model = UserImmoNoPro
        fields = [
            'nom', 'prenom', 'email',
            'password', 'password2', 
            'adresse', 'code_postal',
            'cplt_adresse', 'numero_tel1',
            'numero_tel2', 'actived'
        ]
        

    def clean_password2(self):
        cd = self.cleaned_data
        if cd['password'] != cd['password2']:
            raise forms.ValidationError(
                'Les deux mots de passe ne correspondent pas'
            )
        return cd['password2']



class UserEtablissementForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['cplt_adresse'].widget.attrs.update({
            'rows':5,
            'cols':5,
        })

    email = forms.CharField(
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
    numero_tel1 = PhoneNumberField(
        label='Numéro de télephone',
        region="FR",
        help_text='Votre numéro de télephone',
        widget=PhoneNumberPrefixWidget(
            initial="FR",
        ),

    )

    numero_tel2 = PhoneNumberField(
        label='Numéro portable',
        region="FR",
        help_text='Votre numéro portable',
        widget=PhoneNumberPrefixWidget(
            initial="FR",
        ),
    )
    
    class Meta:
        model = EtablissementUserImmo
        fields = [
            'numero_siren', 'nom_etabl', 
            'nom_representant_etabl',
            'numero_tva_etabl', 'fax_etabl', 
            'numero_tel1', 'numero_tel2',
            'email', 'password', 'password2', 
            'code_postal','adresse', 'cplt_adresse'
        ]

    def clean_password2(self):
        cd = self.cleaned_data
        if cd['password'] != cd['password2']:
            raise forms.ValidationError('Mot de passe non correspondant')
        return cd['password2']

