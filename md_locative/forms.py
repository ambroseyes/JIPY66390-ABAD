"""Formulaires de la gestion locative."""
from core.concurrence import ControleDeConcurrence
from django import forms
from django.utils import timezone

from core.scope import fiches_de_l_agence
from core.services import organisation_de
import datetime
import re
from decimal import Decimal

from md_locative.models import FICHE_BIEN_LOCATIVE_locat, FICHE_LOCATION_locat, TYPE_BAIL, FICHE_CONTRAT_BAIL_locat, FICHE_LOCATAIRE_locat, FICHE_PROPRIETAIRE_locat, RelanceLoyer
from md_locative.relances import CORPS_MAX, OBJET_MAX
from md_reg.forms import appliquer_les_styles


DEBUT_LE_PLUS_ANCIEN_EN_JOURS = 30 * 366
DEBUT_LE_PLUS_LOINTAIN_EN_JOURS = 10 * 366
DUREE_LA_PLUS_LONGUE_EN_JOURS = 30 * 366
MONTANT_MINIMUM = Decimal("0.01")
MONTANT_MAXIMUM = Decimal("5000000")  # loyer + charges (≤ 10 M€) tiennent dans la colonne de 10 chiffres, sur PostgreSQL aussi


class LocataireForm(ControleDeConcurrence, forms.ModelForm):
    class Meta:
        model = FICHE_LOCATAIRE_locat
        fields = ["name", "email", "telephone", "adress"]
        labels = {"name": "Nom du locataire", "email": "Adresse e-mail", "telephone": "Téléphone", "adress": "Adresse"}
        widgets = {"adress": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        appliquer_les_styles(self)

    def clean_email(self):
        """Facultative ; si elle est donnée, unique dans l'agence (sans tenir compte de la casse)."""
        email = (self.cleaned_data.get("email") or "").strip()
        if not email or self.user is None:
            return email
        doublons = fiches_de_l_agence(FICHE_LOCATAIRE_locat.objects.filter(email__iexact=email), self.user)
        if doublons.exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("Un locataire de votre agence a déjà cette adresse e-mail.")
        return email


class FormulaireDeReferentiel(ControleDeConcurrence, forms.ModelForm):
    """Libellé d'un référentiel de l'agence : obligatoire, unique dans l'agence sans tenir compte de la casse. `designation` ou `name` selon le modèle."""
    message_doublon = "Cette désignation existe déjà dans votre agence."

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        appliquer_les_styles(self)

    def _libelle_unique(self, champ):
        libelle = (self.cleaned_data.get(champ) or "").strip()
        organisation = organisation_de(self.user) if self.user is not None else None
        if organisation is not None:
            doublons = self._meta.model.objects.filter(organisation=organisation, **{f"{champ}__iexact": libelle}).exclude(pk=self.instance.pk)
            if doublons.exists():
                raise forms.ValidationError(self.message_doublon)
        return libelle

    def clean_designation(self):
        return self._libelle_unique("designation")

    def clean_name(self):
        return self._libelle_unique("name")


class BienForm(FormulaireDeReferentiel):
    message_doublon = "Un bien de votre agence porte déjà cette désignation."

    class Meta:
        model = FICHE_BIEN_LOCATIVE_locat
        fields = ["designation"]


class TypeBailForm(FormulaireDeReferentiel):
    message_doublon = "Un type de bail de votre agence porte déjà cette désignation."

    class Meta:
        model = TYPE_BAIL
        fields = ["designation"]


class LieuForm(FormulaireDeReferentiel):
    message_doublon = "Un lieu de votre agence porte déjà ce nom."

    class Meta:
        model = FICHE_LOCATION_locat
        fields = ["name"]
        labels = {"name": "Nom du lieu"}


class BailForm(ControleDeConcurrence, forms.ModelForm):
    """Les choix (locataires, colocataires, propriétaires) sont limités à l'agence : une valeur falsifiée est refusée."""
    class Meta:
        model = FICHE_CONTRAT_BAIL_locat
        fields = ["designation", "nature", "locataire", "colocataires", "proprietaire", "adresse_du_bien",
                  "date_debut", "date_fin", "loyer_mensuel", "charges_mensuelles", "depot_garantie"]
        widgets = {
            "date_debut": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "date_fin": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "colocataires": forms.CheckboxSelectMultiple,
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        locataires = fiches_de_l_agence(FICHE_LOCATAIRE_locat.objects.all(), user).order_by("name")
        self.fields["locataire"].queryset = locataires
        self.fields["locataire"].required = True
        self.fields["colocataires"].queryset = locataires
        self.fields["proprietaire"].queryset = fiches_de_l_agence(FICHE_PROPRIETAIRE_locat.objects.all(), user).order_by("name")
        self.fields["date_debut"].required = True
        self.fields["charges_mensuelles"].required = False
        self.fields["depot_garantie"].required = False
        appliquer_les_styles(self)

    def clean_designation(self):
        """Référence unique dans l'agence, casse ignorée (la contrainte de la base ne couvre que le compte)."""
        reference = (self.cleaned_data.get("designation") or "").strip()
        if reference and self.user is not None:
            doublons = fiches_de_l_agence(FICHE_CONTRAT_BAIL_locat.objects.filter(designation__iexact=reference), self.user)
            if doublons.exclude(pk=self.instance.pk).exists():
                raise forms.ValidationError("Un bail de votre agence a déjà cette référence.")
        return reference

    def clean_charges_mensuelles(self):
        charges = self.cleaned_data.get("charges_mensuelles") or Decimal("0")
        if charges < 0:
            raise forms.ValidationError("Les charges ne peuvent pas être négatives.")
        if charges > MONTANT_MAXIMUM:
            raise forms.ValidationError("Les charges ne peuvent pas dépasser 5 000 000 €.")
        return charges

    def clean_depot_garantie(self):
        depot = self.cleaned_data.get("depot_garantie") or Decimal("0")
        if depot < 0:
            raise forms.ValidationError("Le dépôt de garantie ne peut pas être négatif.")
        if depot > MONTANT_MAXIMUM:
            raise forms.ValidationError("Le dépôt de garantie ne peut pas dépasser 5 000 000 €.")
        return depot

    def clean_loyer_mensuel(self):
        loyer = self.cleaned_data.get("loyer_mensuel")
        if loyer is not None and loyer < 0:
            raise forms.ValidationError("Le loyer ne peut pas être négatif.")
        if loyer is not None and loyer > MONTANT_MAXIMUM:
            raise forms.ValidationError("Le loyer ne peut pas dépasser 5 000 000 €.")
        return loyer

    def clean(self):
        cleaned = super().clean()
        debut, fin = cleaned.get("date_debut"), cleaned.get("date_fin")
        if debut and fin and fin < debut:
            self.add_error("date_fin", "La date de fin doit être postérieure ou égale à la date de début.")
        # Bornes qui évitent un échéancier de milliers de lignes à partir d'une faute de frappe sur l'année.
        aujourd_hui = timezone.localdate()
        debut_plausible = True
        if debut and debut < aujourd_hui - datetime.timedelta(days=DEBUT_LE_PLUS_ANCIEN_EN_JOURS):
            self.add_error("date_debut", "La date de début remonte à plus de 30 ans : vérifiez l'année.")
            debut_plausible = False
        if debut and debut > aujourd_hui + datetime.timedelta(days=DEBUT_LE_PLUS_LOINTAIN_EN_JOURS):
            self.add_error("date_debut", "La date de début est dans plus de 10 ans : vérifiez l'année.")
            debut_plausible = False
        # Par soustraction : « début + 30 ans » dépasserait l'an 9999 pour une date de début extrême (OverflowError, erreur 500).
        if debut_plausible and debut and fin and (fin - debut) > datetime.timedelta(days=DUREE_LA_PLUS_LONGUE_EN_JOURS):
            self.add_error("date_fin", "Un bail ne peut pas dépasser 30 ans : vérifiez l'année.")
        loyer, charges = cleaned.get("loyer_mensuel"), cleaned.get("charges_mensuelles")
        if loyer is not None and charges is not None and loyer == 0 and charges == 0:
            self.add_error("loyer_mensuel", "Le loyer et les charges ne peuvent pas être tous les deux nuls.")
        principal = cleaned.get("locataire")
        if principal is not None and principal in (cleaned.get("colocataires") or []):
            self.add_error("colocataires", "Le locataire principal ne peut pas être aussi colocataire.")
        return cleaned


class ReglementForm(forms.Form):
    """Un règlement (éventuellement partiel) d'une échéance : jamais plus que le reste à payer, jamais dans le futur."""
    montant = forms.DecimalField(label="Montant réglé (€)", max_digits=10, decimal_places=2, min_value=MONTANT_MINIMUM)
    date_reglement = forms.DateField(label="Date du règlement (aujourd'hui si vide)", required=False,
                                     widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))
    # Générée à l'affichage du formulaire : un double clic ou un rechargement renvoie la même clé, donc ne règle qu'une fois.
    cle_idempotence = forms.CharField(widget=forms.HiddenInput, max_length=100, required=False)

    def __init__(self, *args, echeance, **kwargs):
        super().__init__(*args, **kwargs)
        self.echeance = echeance
        appliquer_les_styles(self)

    def clean_montant(self):
        montant = self.cleaned_data["montant"]
        if montant > self.echeance.reste_a_payer:
            raise forms.ValidationError(f"Ce montant dépasse le reste à payer ({self.echeance.reste_a_payer} €).")
        return montant

    def clean_date_reglement(self):
        date = self.cleaned_data.get("date_reglement") or timezone.localdate()
        if date > timezone.localdate():
            raise forms.ValidationError("Un règlement ne peut pas être daté dans le futur.")
        return date


_CONTROLE_SAUF_SAUT_DE_LIGNE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class RelanceForm(ControleDeConcurrence, forms.ModelForm):
    """Le texte d'un brouillon : rien d'autre ne se modifie (ni statut, ni mois, ni niveau)."""
    class Meta:
        model = RelanceLoyer
        fields = ["objet", "corps"]
        labels = {"objet": "Objet", "corps": "Texte de la relance"}
        widgets = {"corps": forms.Textarea(attrs={"rows": 14})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["objet"].max_length = OBJET_MAX
        self.fields["corps"].max_length = CORPS_MAX
        appliquer_les_styles(self)

    def clean_objet(self):
        objet = (self.cleaned_data.get("objet") or "").strip()
        if re.search(r"[\x00-\x1f\x7f]", objet):
            raise forms.ValidationError("L'objet doit tenir sur une seule ligne, sans caractère de contrôle.")
        return objet

    def clean_corps(self):
        corps = (self.cleaned_data.get("corps") or "").replace("\r\n", "\n").replace("\r", "\n").strip()
        if len(corps) > CORPS_MAX:
            raise forms.ValidationError(f"Le texte ne peut pas dépasser {CORPS_MAX} caractères.")
        return _CONTROLE_SAUF_SAUT_DE_LIGNE.sub("", corps)
