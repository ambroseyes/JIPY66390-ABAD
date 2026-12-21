"""Formulaire de dépôt d'un bail à lire (INV-05). Le contrôle du fichier reste dans `md_locative.ocr`."""
from django import forms


class DepotBailForm(forms.Form):
    fichier = forms.FileField(label="Fichier du bail (PDF ou scan)", error_messages={"required": "Choisissez un fichier."})
