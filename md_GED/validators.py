"""Contrôles appliqués à tout fichier envoyé dans la GED."""
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError

from core import antivirus
from core.controle_contenu import controler_contenu, controler_nom


def _taille_lisible(octets):
    if octets >= 1024 * 1024:
        return f"{octets / (1024 * 1024):.0f} Mo".replace(".0", "")
    return f"{max(octets // 1024, 1)} Ko"


def valider_fichier(fichier):
    controler_nom(fichier.name)
    extension = Path(fichier.name).suffix.lower().lstrip(".")
    autorisees = settings.GED_EXTENSIONS_AUTORISEES
    if extension not in autorisees:
        raise ValidationError(
            "Ce type de fichier n'est pas accepté. Types acceptés : " + ", ".join(autorisees) + ".")
    if fichier.size == 0:
        raise ValidationError("Le fichier est vide.")
    if fichier.size > settings.GED_TAILLE_MAX_OCTETS:
        raise ValidationError(
            f"Le fichier dépasse la taille maximale autorisée ({_taille_lisible(settings.GED_TAILLE_MAX_OCTETS)}).")
    if getattr(fichier, "_committed", False):
        return  # fichier déjà enregistré (nouvelle validation de la fiche) : son contenu a été contrôlé à l'envoi
    controler_contenu(fichier, extension)
    antivirus.statut_du_flux(fichier)      # lève ValidationError si le moteur (s'il est configuré) trouve un fichier infecté
