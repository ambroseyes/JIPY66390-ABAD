import re

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import PasswordResetForm, SetPasswordForm
from django.contrib.auth.password_validation import validate_password
from django.core.validators import validate_email
from types import SimpleNamespace

from accounts.reinitialisation import FormulaireReinitialisation
from accounts.models import EntrepriseUserImmo, EtablissementUserImmo, UserImmoNoPro
from core.mot_de_passe import aide_nouveau_mot_de_passe
from md_reg.forms import appliquer_les_styles

# Saisie assistée par le navigateur (WCAG 1.3.5) : le type d'information attendu pour chaque champ des pages d'accès.
AUTOCOMPLETE = {
    "prenom": "given-name", "nom": "family-name", "email": "email", "password": "new-password", "password2": "new-password",
    "numero_tel1": "tel", "numero_tel2": "tel", "code_postal": "postal-code", "adresse": "address-line1", "cplt_adresse": "address-line2",
    "nom_entreprise": "organization", "nom_etabl": "organization",
}


# Clavier adapté sur mobile (attribut `inputmode`) : aucun effet sur la validation, qui reste faite par le serveur.
INPUTMODE = {
    "numero_tel1": "tel", "numero_tel2": "tel", "fax_etabl": "tel", "fax_entrep": "tel", "code_postal": "numeric",
    "numero_siren": "numeric", "numero_siret": "numeric", "email": "email", "email_entrep": "email",
}

# Aide contextuelle affichée sous le champ (lue par les lecteurs d'écran via `aria-describedby`).
AIDES = {
    "email": "Cette adresse sert d'identifiant de connexion et reçoit le lien d'accès.",
    "password2": "Saisissez de nouveau le même mot de passe.",
    "numero_tel1": "Téléphone fixe, au format international : +33 1 23 45 67 89.",
    "numero_tel2": "Portable, au format international : +33 6 12 34 56 78.",
    "code_postal": "Cinq chiffres pour la France.",
    "cplt_adresse": "Bâtiment, étage, boîte postale… (facultatif).",
    "numero_siren": "9 chiffres, sur votre extrait Kbis ou votre avis de situation.",
    "numero_siret": "14 chiffres, sur votre extrait Kbis ou votre avis de situation.",
    "numero_tva_etabl": "Facultatif. Exemple : FR12345678901.",
    "numero_tva_entrep": "Facultatif. Exemple : FR12345678901.",
    "fax_etabl": "Numéro de fax, au format international.",
    "fax_entrep": "Numéro de fax, au format international.",
    "email_entrep": "Adresse de contact de l'entreprise (peut différer de votre adresse de connexion).",
}


class HabillageAcces:
    """Style de la charte (champ, case), `autocomplete`, `inputmode` et aide de chaque champ, appliqués une fois le formulaire construit."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        appliquer_les_styles(self)
        for nom, valeur in AUTOCOMPLETE.items():
            if nom in self.fields:
                self.fields[nom].widget.attrs.setdefault("autocomplete", valeur)
        for nom, valeur in INPUTMODE.items():
            if nom in self.fields:
                self.fields[nom].widget.attrs.setdefault("inputmode", valeur)
        for nom, aide in AIDES.items():
            if nom in self.fields:
                self.fields[nom].help_text = aide
        for nom in ("email", "email_entrep"):
            if nom in self.fields:
                self.fields[nom].widget.attrs.update({"autocapitalize": "none", "spellcheck": "false"})


# Champs de profil comparés au mot de passe (SEC-09) ; les mêmes noms figurent dans AUTH_PASSWORD_VALIDATORS (`user_attributes`).
CHAMPS_COMPARES_AU_MOT_DE_PASSE = ("email", "nom", "prenom", "nom_entreprise", "nom_representant", "nom_etabl", "nom_representant_etabl")

LIBELLES_COMPARES = {
    "username": "adresse e-mail", "email": "adresse e-mail", "nom": "nom", "prenom": "prénom", "nom_entreprise": "nom de l'entreprise",
    "nom_representant": "nom du représentant", "nom_etabl": "nom de l'établissement", "nom_representant_etabl": "nom du représentant",
}

MESSAGE_ADRESSE_INVALIDE = "Saisissez une adresse e-mail valide, par exemple nom@exemple.fr."


class ChampsDeConnexion(forms.Form):
    """E-mail et mots de passe des trois inscriptions : mêmes champs, mêmes contrôles, mêmes messages (sans toucher à l'authentification elle-même)."""

    email = forms.CharField(
        max_length=150,  # l'adresse sert de nom d'utilisateur (150 caractères au plus)
        label="E-mail",
        widget=forms.EmailInput(attrs={'placeholder': 'Votre adresse email'}),
    )
    password = forms.CharField(
        label="Mot de passe",
        help_text=aide_nouveau_mot_de_passe(),
        widget=forms.PasswordInput(attrs={'placeholder': 'Votre mot de passe'}),
    )
    password2 = forms.CharField(
        label='Confirmer le mot de passe',
        widget=forms.PasswordInput(attrs={'placeholder': 'Confirmer votre mot de passe'}),
    )

    def clean_email(self):
        email = (self.cleaned_data.get("email") or "").strip()
        try:
            validate_email(email)
        except forms.ValidationError:
            raise forms.ValidationError(MESSAGE_ADRESSE_INVALIDE, code="invalid") from None
        return email    # l'existence d'un compte n'est JAMAIS révélée ici : la vue y répond de la même façon qu'à une adresse neuve (D-R-03)

    def clean_password2(self):
        cd = self.cleaned_data
        if cd.get('password') != cd.get('password2'):
            raise forms.ValidationError('Les deux mots de passe ne correspondent pas : saisissez le même mot de passe dans les deux champs.')
        return cd['password2']

    def clean(self):
        """SEC-09 : la similarité se juge sur l'ensemble du formulaire (e-mail, nom, prénom, raison sociale) : le validateur reçoit un profil provisoire.
        Le contrôle ne consulte jamais la base : sa réponse ne dépend pas de l'existence de l'adresse (D-R-03)."""
        cd = super().clean()
        mot_de_passe = cd.get("password2")
        if mot_de_passe and not self.has_error("password2"):
            try:
                validate_password(mot_de_passe, user=self._profil_provisoire(cd))
            except forms.ValidationError as erreur:
                self.add_error("password2", erreur)
        return cd

    @staticmethod
    def _profil_provisoire(cd):
        profil = SimpleNamespace(username=cd.get("email"), **{nom: cd.get(nom) for nom in CHAMPS_COMPARES_AU_MOT_DE_PASSE})
        # Le validateur lit le libellé du champ dans `_meta` pour son message d'erreur.
        profil._meta = SimpleNamespace(get_field=lambda nom: SimpleNamespace(verbose_name=LIBELLES_COMPARES.get(nom, nom)))
        return profil

User = get_user_model()

class UserForm(forms.ModelForm):
    class Meta:
        model=User
        fields=['email', 'password']

    def clean_email(self):
        """Aucun refus pour doublon : il révélerait qu'un compte existe (énumération). La vue traite l'adresse déjà connue (D-R-03)."""
        return (self.cleaned_data.get("email") or "").strip()

    def validate_unique(self):
        """`User.email` est déclaré unique (accounts/models.py) : le contrôle d'unicité du ModelForm répondrait « Email déjà pris en compte »,
        soit la même fuite. L'unicité reste garantie par la base (identifiant unique) et par la vue."""
        exclusions = self._get_validation_exclusions() | {"email"}
        self.instance.validate_unique(exclude=exclusions)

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


class UserPasswordResetForm(HabillageAcces, FormulaireReinitialisation):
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



class UserEntrepriseForm(ChampsDeConnexion, HabillageAcces, forms.ModelForm):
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
        



class UserParticularForm(ChampsDeConnexion, HabillageAcces, forms.ModelForm):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['cplt_adresse'].widget.attrs.update({
            'rows':5,
            'cols':5,
        })



    class Meta:
        model = UserImmoNoPro
        fields = [
            'nom', 'prenom', 'email', 
            'password', 'password2', 
            'adresse', 'code_postal',
            'cplt_adresse', 'numero_tel1',
            'numero_tel2'
        ]
        




class UserEtablissementForm(ChampsDeConnexion, HabillageAcces, forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['cplt_adresse'].widget.attrs.update({
            'rows':5,
            'cols':5,
        })

    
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


