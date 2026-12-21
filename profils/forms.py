"""Formulaire du profil : n'expose que les champs demandés (page complète ou formulaire contextuel d'une fonctionnalité)."""
from collections.abc import Sequence

from django import forms
from django.db import transaction

from profils.champs import (
    CHAMPS_BOOLEENS,
    FABRIQUES,
    NOMS_UTILISATEUR,
    normaliser_identifiant,
    normaliser_telephone,
)
from profils.pays import code_postal_valide
from profils.services import assurer_profil
from profils.valeurs import lire_valeurs

CHAMPS_INFORMATIONS = ("prenom", "nom", "telephone", "adresse", "complement_adresse", "code_postal", "ville", "pays", "alertes_sms", "langue")
CHAMPS_PROFESSIONNELS = ("type_utilisateur", "type_activite", "raison_sociale", "identifiant_entreprise", "numero_tva", "fonction")


class FormulaireProfil(forms.Form):
    """`obligatoires=True` : formulaire contextuel, chaque champ demandé est indispensable. Sinon tout est facultatif (enregistrement partiel)."""

    def __init__(self, user, champs: Sequence[str], *args, obligatoires: bool = False, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        self.valeurs_actuelles = lire_valeurs(user)
        for nom in champs:
            self.fields[nom] = FABRIQUES[nom](obligatoires)
            actuel = self.valeurs_actuelles.get(nom, "")
            self.fields[nom].initial = actuel
        self._initialiser_preferences()

    def _initialiser_preferences(self) -> None:
        from profils.models import ProfilUtilisateur
        profil = ProfilUtilisateur.objects.filter(user=self.user).first()
        for nom in ("alertes_sms", "langue"):
            if nom in self.fields and profil is not None:
                self.fields[nom].initial = getattr(profil, nom)

    def _pays_effectif(self) -> str:
        if "pays" in self.fields:
            return self.cleaned_data.get("pays", "")
        return self.valeurs_actuelles.get("pays", "")

    def clean(self):
        donnees = super().clean()
        pays = self._pays_effectif()
        if donnees.get("telephone"):
            self._normaliser("telephone", lambda v: normaliser_telephone(v, pays))
        if donnees.get("identifiant_entreprise"):
            self._normaliser("identifiant_entreprise", lambda v: normaliser_identifiant(v, pays))
        postal = donnees.get("code_postal")
        if postal and not code_postal_valide(postal, pays):
            self.add_error("code_postal", "Code postal invalide pour ce pays (France : 5 chiffres).")
        return self.cleaned_data

    def _normaliser(self, nom: str, fonction) -> None:
        try:
            self.cleaned_data[nom] = fonction(self.cleaned_data[nom])
        except ValueError as erreur:
            self.add_error(nom, str(erreur))

    @transaction.atomic
    def save(self):
        """Écrit les seuls champs du formulaire : le nom sur l'utilisateur, le reste sur son profil (créé vide au besoin)."""
        profil = assurer_profil(self.user)
        sur_utilisateur = [nom for nom in self.cleaned_data if nom in NOMS_UTILISATEUR]
        for nom in sur_utilisateur:
            setattr(self.user, NOMS_UTILISATEUR[nom], self.cleaned_data[nom])
        if sur_utilisateur:
            self.user.save(update_fields=[NOMS_UTILISATEUR[nom] for nom in sur_utilisateur])
        sur_profil = [nom for nom in self.cleaned_data if nom not in NOMS_UTILISATEUR]
        for nom in sur_profil:
            valeur = self.cleaned_data[nom]
            setattr(profil, nom, bool(valeur) if nom in CHAMPS_BOOLEENS else valeur)
        if sur_profil:
            profil.save(update_fields=[*sur_profil, "modifie_le"])
        return profil
