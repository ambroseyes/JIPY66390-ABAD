"""Formulaires du cycle de vie d'un bail (INV-06). Les règles restent dans `md_locative.cycle_bail` : ici, seulement la saisie et sa forme."""
import uuid

from django import forms

from md_locative import cycle_bail as cycle
from md_reg.forms import appliquer_les_styles

DATE = forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")


class FormulaireCycle(forms.Form):
    """Base : une clé d'idempotence par affichage du formulaire (un double envoi n'écrit qu'une ligne) et le motif."""
    cle = forms.CharField(widget=forms.HiddenInput, max_length=100, required=False)
    date_effet = forms.DateField(label="Date d'effet", widget=DATE, input_formats=["%Y-%m-%d"])
    motif = forms.CharField(label="Motif", max_length=cycle.LONGUEUR_MOTIF, required=False)
    motif_obligatoire = True

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["cle"].initial = uuid.uuid4().hex
        appliquer_les_styles(self)

    def clean_motif(self):
        motif = self.cleaned_data["motif"].strip()
        if self.motif_obligatoire and not motif:
            raise forms.ValidationError("Le motif est obligatoire.")
        return motif

    def donnees(self):
        """Arguments de `cycle.effectuer` ; les champs vides sont omis (« inchangé »)."""
        return {nom: valeur for nom, valeur in self.cleaned_data.items() if nom != "cle" and valeur not in (None, "")}


class AvenantForm(FormulaireCycle):
    loyer_mensuel = forms.DecimalField(label="Nouveau loyer mensuel (€, vide : inchangé)", required=False, min_value=0, max_digits=10, decimal_places=2)
    charges_mensuelles = forms.DecimalField(label="Nouvelles charges mensuelles (€, vide : inchangées)", required=False, min_value=0,
                                            max_digits=10, decimal_places=2)
    date_fin = forms.DateField(label="Nouvelle date de fin (vide : inchangée)", required=False, widget=DATE, input_formats=["%Y-%m-%d"])


class RenouvellementForm(FormulaireCycle):
    date_fin = forms.DateField(label="Nouvelle date de fin", widget=DATE, input_formats=["%Y-%m-%d"])
    loyer_mensuel = forms.DecimalField(label="Nouveau loyer mensuel (€, vide : inchangé)", required=False, min_value=0, max_digits=10, decimal_places=2)


class SortieForm(FormulaireCycle):
    date_effet = forms.DateField(label="Date de sortie", widget=DATE, input_formats=["%Y-%m-%d"])


class RestitutionForm(FormulaireCycle):
    motif_obligatoire = False
    date_effet = forms.DateField(label="Date de restitution", widget=DATE, input_formats=["%Y-%m-%d"])
    montant_restitue = forms.DecimalField(label="Montant restitué (€)", min_value=0, max_digits=10, decimal_places=2)
    motif = forms.CharField(label="Motif de la retenue (obligatoire si une partie est retenue)", max_length=cycle.LONGUEUR_MOTIF, required=False)

    def donnees(self):
        donnees = super().donnees()
        donnees["montant_restitue"] = self.cleaned_data["montant_restitue"]      # 0 est une valeur valide, pas « vide »
        return donnees


class ArchivageForm(FormulaireCycle):
    motif_obligatoire = False
    date_effet = forms.DateField(label="Date d'archivage", widget=DATE, input_formats=["%Y-%m-%d"])


FORMULAIRES = {cycle.AVENANT: AvenantForm, cycle.RENOUVELLEMENT: RenouvellementForm, cycle.SORTIE: SortieForm,
               cycle.RESTITUTION_DEPOT: RestitutionForm, cycle.ARCHIVAGE: ArchivageForm}
