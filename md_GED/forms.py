"""Formulaires de la GED : classeurs et documents du compte connecté."""
from core.concurrence import ControleDeConcurrence
from django import forms
from accounts.utility.per_account_unique import PerAccountUniqueMixin
from core.scope import fiches_de_l_agence

from md_GED.models import FICHE_CLASSEUR, FICHE_DOCUMENT
from md_locative.models import FICHE_PROPRIETAIRE_locat
from md_reg.forms import appliquer_les_styles


class ClasseGDForm(ControleDeConcurrence, forms.ModelForm):
    class Meta:
        model = FICHE_CLASSEUR
        fields = ["name"]
        labels = {"name": "Nom du classeur"}

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        appliquer_les_styles(self)

    def clean_name(self):
        nom = self.cleaned_data["name"].strip()
        doublons = fiches_de_l_agence(FICHE_CLASSEUR.objects.filter(name__iexact=nom), self.user)
        if self.user is not None and doublons.exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("Ce classeur existe déjà.")
        return nom


class DocumentGDForm(ControleDeConcurrence, PerAccountUniqueMixin, forms.ModelForm):
    per_account_unique = ("name",)
    duplicate_message = "Un document de ce nom existe déjà dans votre agence."

    """Les liens vers les biens, copropriétés, contacts, baux et immeubles ne sont pas proposés :
    aucun écran ne permet encore de les créer, et leurs listes ne sont pas limitées à un compte."""

    class Meta:
        model = FICHE_DOCUMENT
        fields = ["name", "fichier", "classeur", "proprietaire", "document_interne"]
        labels = {"name": "Nom du document", "fichier": "Fichier", "classeur": "Classeur",
                  "proprietaire": "Propriétaire concerné", "document_interne": "Document interne"}
        widgets = {"fichier": forms.FileInput()}

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, user=user, **kwargs)
        mes_classeurs = fiches_de_l_agence(FICHE_CLASSEUR.objects.all(), user).order_by("name") if user is not None \
            else FICHE_CLASSEUR.objects.none()
        mes_proprietaires = fiches_de_l_agence(FICHE_PROPRIETAIRE_locat.objects.all(), user).order_by("name") if user is not None \
            else FICHE_PROPRIETAIRE_locat.objects.none()
        self.fields["classeur"].queryset = mes_classeurs
        self.fields["classeur"].empty_label = "Aucun classeur"
        self.fields["proprietaire"].queryset = mes_proprietaires
        self.fields["proprietaire"].empty_label = "Aucun propriétaire"
        self.fields["fichier"].help_text = "Types acceptés : pdf, images, Word, Excel, texte."
        appliquer_les_styles(self)
