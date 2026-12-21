"""Validation et enregistrement des informations professionnelles (collectées, jamais déduites)."""
from comptes.models import ProfilProfessionnel

TAILLE_SIRET = 14
CHAMPS_PROFIL = ("raison_sociale", "siret", "activite", "telephone", "adresse")


def nettoyer(profil: dict | None) -> dict:
    return {champ: str((profil or {}).get(champ, "") or "").strip() for champ in CHAMPS_PROFIL}


def erreurs(profil: dict, *, siret_obligatoire: bool = False) -> list[str]:
    problemes = []
    if not profil["raison_sociale"]:
        problemes.append("La raison sociale est obligatoire.")
    elif len(profil["raison_sociale"]) > 200:
        problemes.append("La raison sociale ne peut pas dépasser 200 caractères.")
    siret = profil["siret"]
    if siret and not (siret.isdigit() and len(siret) == TAILLE_SIRET):
        problemes.append(f"Le SIRET doit comporter {TAILLE_SIRET} chiffres.")
    if siret_obligatoire and not siret:
        problemes.append("Le SIRET est obligatoire pour un compte entreprise.")
    return problemes


def enregistrer(organisation, profil: dict) -> ProfilProfessionnel:
    valeurs = {champ: profil[champ] for champ in CHAMPS_PROFIL}
    objet, _ = ProfilProfessionnel.objects.update_or_create(organisation=organisation, defaults=valeurs)
    return objet


def instantane(organisation) -> dict:
    profil = ProfilProfessionnel.objects.filter(organisation=organisation).first()
    return {champ: getattr(profil, champ) for champ in CHAMPS_PROFIL} if profil else {}
