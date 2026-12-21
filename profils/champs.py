"""Construction et validation des champs de formulaire du profil (une entrée par champ de `completude.CHAMPS`, plus les préférences)."""
import re
from collections.abc import Callable

import phonenumbers
from django import forms

from profils.models import Langue, TypeActivite, TypeUtilisateur
from profils.pays import PAYS

REGION_PAR_DEFAUT = "FR"
_SIRET = re.compile(r"\A[0-9]{14}\Z")
_IDENTIFIANT_GENERIQUE = re.compile(r"\A[A-Za-z0-9][A-Za-z0-9 .\-/]{1,29}\Z")
_SEPARATEURS = re.compile(r"[\s.\-()]")


def normaliser_telephone(saisie: str, pays: str) -> str:
    """Numéro au format international (+33612345678). `ValueError` si la saisie n'est pas un numéro plausible. Sans pays : région par défaut (France)."""
    brut = _SEPARATEURS.sub("", saisie)
    if brut.startswith("00"):
        brut = "+" + brut[2:]
    try:
        numero = phonenumbers.parse(brut, None if brut.startswith("+") else (pays or REGION_PAR_DEFAUT))
    except phonenumbers.NumberParseException as erreur:
        raise ValueError("Saisissez un numéro de téléphone valide, par exemple +33 6 12 34 56 78.") from erreur
    if not phonenumbers.is_possible_number(numero):
        raise ValueError("Ce numéro de téléphone n'a pas une longueur valide pour ce pays.")
    return phonenumbers.format_number(numero, phonenumbers.PhoneNumberFormat.E164)


def normaliser_identifiant(saisie: str, pays: str) -> str:
    """SIRET (14 chiffres) pour la France, forme générique ailleurs. `ValueError` sinon."""
    if pays == "FR" or not pays:
        chiffres = re.sub(r"\s", "", saisie)
        if _SIRET.match(chiffres):
            return chiffres
        if pays == "FR":
            raise ValueError("Le numéro SIRET doit comporter exactement 14 chiffres.")
    if not _IDENTIFIANT_GENERIQUE.match(saisie):
        raise ValueError("Numéro d'immatriculation invalide (2 à 30 caractères : lettres, chiffres, espaces, points, tirets).")
    return saisie


def _texte(libelle: str, longueur: int, obligatoire: bool, aide: str = "") -> forms.CharField:
    return forms.CharField(label=libelle, max_length=longueur, required=obligatoire, strip=True, help_text=aide)


def _choix(libelle: str, choix, obligatoire: bool) -> forms.ChoiceField:
    return forms.ChoiceField(label=libelle, choices=[("", "— Choisir —"), *choix], required=obligatoire)


FABRIQUES: dict[str, Callable[[bool], forms.Field]] = {
    "prenom": lambda o: _texte("Prénom", 150, o),
    "nom": lambda o: _texte("Nom", 150, o),
    "telephone": lambda o: _texte("Téléphone", 25, o, "Avec l'indicatif du pays de préférence, par exemple +33 6 12 34 56 78."),
    "adresse": lambda o: _texte("Adresse", 200, o),
    "complement_adresse": lambda o: _texte("Complément d'adresse", 200, False),
    "code_postal": lambda o: _texte("Code postal", 12, o),
    "ville": lambda o: _texte("Ville", 100, o),
    "pays": lambda o: _choix("Pays", PAYS, o),
    "type_utilisateur": lambda o: _choix("Type d'utilisateur", TypeUtilisateur.choices, o),
    "type_activite": lambda o: _choix("Type d'activité", TypeActivite.choices, o),
    "raison_sociale": lambda o: _texte("Nom de l'activité ou de l'entreprise", 200, o),
    "identifiant_entreprise": lambda o: _texte("Numéro d'immatriculation", 30, o, "En France : le SIRET, 14 chiffres."),
    "numero_tva": lambda o: _texte("Numéro de TVA", 30, False),
    "fonction": lambda o: _texte("Fonction", 100, o),
    "alertes_sms": lambda o: forms.BooleanField(label="Recevoir des alertes par SMS", required=False),
    "langue": lambda o: forms.ChoiceField(label="Langue", choices=Langue.choices, required=o),
}
NOMS_UTILISATEUR = {"prenom": "first_name", "nom": "last_name"}
CHAMPS_BOOLEENS = frozenset({"alertes_sms"})
