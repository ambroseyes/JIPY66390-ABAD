"""Formulaire d'entrée d'un locataire (INV-07) : la saisie du bail, validée comme un bail, plus la clé d'idempotence de l'entrée."""
import uuid

from django import forms

from md_locative.forms import BailForm


class EntreeBailForm(BailForm):
    cle = forms.CharField(widget=forms.HiddenInput, max_length=100, required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["cle"].initial = uuid.uuid4().hex

    def save(self, commit=True):                    # jamais utilisé : le bail est créé par `md_locative.entree`, étape par étape
        raise NotImplementedError("Le bail d'une entrée est créé par l'orchestration.")

    def donnees_du_bail(self):
        return {nom: valeur for nom, valeur in self.cleaned_data.items() if nom not in ("cle", "etat_de_la_fiche")}
