"""Formulaires du registre des mandats et des propriétaires."""
from core.concurrence import ControleDeConcurrence
from django import forms
from django.db.models import Q
from core.lecture_valeurs import lire_montant_positif_ou_nul, lire_taux
from core.scope import fiches_de_l_agence
from core.services import organisation_de

from md_locative.models import FICHE_PROPRIETAIRE_locat, TYPE_BAIL
from md_reg.models import FICHE_AUTRE_INFOS, FICHE_PROJET_MANDAT


def appliquer_les_styles(form):
    """Classes CSS de la charte : un champ de saisie ou une case à cocher."""
    for field in form.fields.values():
        field.widget.attrs["class"] = "case" if isinstance(field.widget, forms.CheckboxInput) else "champ"


class ProprietaireForm(forms.ModelForm):
    class Meta:
        model = FICHE_PROPRIETAIRE_locat
        fields = ["name", "email", "adress"]
        labels = {"name": "Nom du propriétaire", "email": "Adresse e-mail", "adress": "Adresse"}
        widgets = {"adress": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        appliquer_les_styles(self)

    def clean_email(self):
        email = self.cleaned_data["email"].strip()
        doublons = fiches_de_l_agence(FICHE_PROPRIETAIRE_locat.objects.filter(email__iexact=email), self.user)
        if self.user is not None and doublons.exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("Vous avez déjà un propriétaire avec cette adresse e-mail.")
        return email


class MandatBaseForm(ControleDeConcurrence, forms.ModelForm):
    date_deb = forms.DateField(label="Date de début", widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))
    date_fin = forms.DateField(label="Date de fin", widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))

    class Meta:
        model = FICHE_PROJET_MANDAT
        fields = ["numero_projet_mandat", "proprio_mandat", "date_deb", "date_fin", "observations"]
        labels = {"numero_projet_mandat": "Numéro", "proprio_mandat": "Propriétaire / mandant",
                  "observations": "Observations"}
        help_texts = {"numero_projet_mandat": "Ce numéro doit être unique dans votre registre.",
                      "proprio_mandat": "", "observations": ""}
        widgets = {"observations": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        owners = fiches_de_l_agence(FICHE_PROPRIETAIRE_locat.objects.all(), user).order_by("name") if user is not None \
            else FICHE_PROPRIETAIRE_locat.objects.none()
        self.fields["proprio_mandat"].queryset = owners
        self.fields["proprio_mandat"].empty_label = "Choisir un propriétaire"
        appliquer_les_styles(self)

    def clean_numero_projet_mandat(self):
        numero = self.cleaned_data["numero_projet_mandat"].strip()
        doublons = fiches_de_l_agence(FICHE_PROJET_MANDAT.objects.filter(numero_projet_mandat=numero), self.user)
        if self.user is not None and doublons.exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("Ce numéro est déjà utilisé dans votre registre.")
        return numero

    def clean(self):
        cleaned = super().clean()
        debut, fin = cleaned.get("date_deb"), cleaned.get("date_fin")
        if debut and fin and fin < debut:
            self.add_error("date_fin", "La date de fin doit être postérieure ou égale à la date de début.")
        return cleaned


class MandatForm(MandatBaseForm):
    """Mandat de gestion."""


class ProjetMandatForm(MandatBaseForm):
    """Projet de mandat, à transformer plus tard en mandat."""


MESSAGE_TAUX = "Saisissez un taux en pourcentage, de 0 à 100, avec au plus trois décimales, par exemple 8 ou 5,5."
MESSAGE_HONORAIRE = "Saisissez un montant en euros, positif ou nul, avec au plus deux décimales, par exemple 150,50."


def _lire_la_saisie(formulaire, champ, lire, message):
    """Lit la saisie d'un champ avec la règle partagée ; l'erreur ne répète jamais la valeur saisie."""
    try:
        return lire(formulaire.cleaned_data.get(champ))
    except ValueError:
        raise forms.ValidationError(message) from None


class AutreInfosForm(forms.ModelForm):
    # Saisie en texte (virgule ou point, « 5 % », « 150 € ») : la lecture est la règle partagée avec la commande de contrôle et la migration.
    taux_ht = forms.CharField(label="Taux HT (en %)", required=False)
    taux_tva = forms.CharField(label="Taux TVA (en %)", required=False)
    honoraire_ht_rech_locat = forms.CharField(label="Honoraire de recherche du locataire (en €)", required=False)
    honoraire_ht_etat_lieu = forms.CharField(label="Honoraire HT état des lieux (en €)", required=False)

    def clean_taux_ht(self):
        return _lire_la_saisie(self, "taux_ht", lire_taux, MESSAGE_TAUX)

    def clean_taux_tva(self):
        return _lire_la_saisie(self, "taux_tva", lire_taux, MESSAGE_TAUX)

    def clean_honoraire_ht_rech_locat(self):
        return _lire_la_saisie(self, "honoraire_ht_rech_locat", lire_montant_positif_ou_nul, MESSAGE_HONORAIRE)

    def clean_honoraire_ht_etat_lieu(self):
        return _lire_la_saisie(self, "honoraire_ht_etat_lieu", lire_montant_positif_ou_nul, MESSAGE_HONORAIRE)

    class Meta:
        model = FICHE_AUTRE_INFOS
        fields = [
            "depot_garantie_conserv", "provision_charge", "type_bail", "mandataire_rech_loc", "taux_ht",
            "base_calcul", "taux_tva", "honoraire_ht_rech_locat", "honoraire_ht_etat_lieu", "superficie", "zone",
        ]
        labels = {
            "depot_garantie_conserv": "Dépôt de garantie",
            "provision_charge": "Provision pour charges",
            "mandataire_rech_loc": "Mandataire de recherche du locataire",
            "type_bail": "Type de bail concerné",
        }
        widgets = {
            "depot_garantie_conserv": forms.CheckboxInput(),
            "provision_charge": forms.CheckboxInput(),
            "mandataire_rech_loc": forms.CheckboxInput(),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["type_bail"].empty_label = "Non précisé"
        # B : seulement les types de bail de l'agence ; sans compte connecté, aucun choix.
        organisation = organisation_de(user) if user is not None else None
        types = TYPE_BAIL.objects.filter(Q(organisation=organisation) | Q(pk=self.instance.type_bail_id)) if organisation is not None else TYPE_BAIL.objects.none()
        self.fields["type_bail"].queryset = types      # la valeur déjà enregistrée reste proposée (type resté sans agence par la reprise)
        appliquer_les_styles(self)
