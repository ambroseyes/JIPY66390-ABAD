from django import forms


class CodeForm(forms.Form):
    code = forms.CharField(label="Code", max_length=32, strip=True, widget=forms.TextInput(attrs={"autocomplete": "one-time-code", "inputmode": "text"}))


class MotDePasseForm(forms.Form):
    mot_de_passe = forms.CharField(label="Mot de passe actuel", widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}))
