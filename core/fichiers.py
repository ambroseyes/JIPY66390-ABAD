"""Sortie d'un fichier privé (SEC-12) : une seule façon de répondre à un téléchargement, avec un type FORCÉ par liste d'autorisation.

Le type ne vient jamais du contenu ni du nom envoyé : seulement de l'extension du fichier STOCKÉ, parmi une liste fermée ; tout le reste sort en
`application/octet-stream`. Toujours en pièce jointe, `nosniff`, sans cache, et une politique `sandbox` qui neutralise tout contenu actif.
"""
from pathlib import Path

from django.http import FileResponse

from core.agence_active import adhesion_active
from core.autorisation import peut
from core.catalogue import DONNEES_LIRE

TYPES_AUTORISES = {
    ".pdf": "application/pdf", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
    ".doc": "application/msword", ".xls": "application/vnd.ms-excel",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".odt": "application/vnd.oasis.opendocument.text", ".ods": "application/vnd.oasis.opendocument.spreadsheet",
    ".txt": "text/plain; charset=utf-8", ".csv": "text/csv; charset=utf-8",
}
TYPE_PAR_DEFAUT = "application/octet-stream"


def type_force(nom_stocke: str) -> str:
    return TYPES_AUTORISES.get(Path(nom_stocke or "").suffix.lower(), TYPE_PAR_DEFAUT)


def lecture_permise(user) -> bool:
    """Un membre d'agence doit détenir `donnees.lire` ; un compte sans agence ne lit que ses propres fiches (le périmètre l'impose déjà)."""
    if not getattr(user, "is_authenticated", False):
        return False
    if not adhesion_active(user).exists():
        return True
    return peut(user, DONNEES_LIRE)


def reponse_telechargement(fichier_ouvert, nom_stocke: str, nom_affiche: str) -> FileResponse:
    reponse = FileResponse(fichier_ouvert, as_attachment=True, filename=nom_affiche, content_type=type_force(nom_stocke))
    reponse["X-Content-Type-Options"] = "nosniff"
    reponse["Cache-Control"] = "private, no-store"
    reponse["Pragma"] = "no-cache"
    reponse["Content-Security-Policy"] = "default-src 'none'; sandbox"
    return reponse


def refuser_lecture(request, objet_type: str):
    """403 + trace d'audit « refus » (jamais le contenu ni le nom du fichier)."""
    from audit.models import Action, Resultat
    from audit.services import record
    from core.http import forbidden
    record(Action.REFUS_ACCES, request=request, resultat=Resultat.REFUS, objet_type=objet_type,
           details={"motif": "lecture_non_autorisee", "route": getattr(request.resolver_match, "url_name", "") or ""})
    return forbidden(request, "Votre rôle ne permet pas de consulter les documents de l'agence.")


def refuser_non_valide(request, objet_type: str):
    """403 + trace d'audit : le fichier est en attente d'analyse ou refusé, il ne sort pas comme un fichier validé."""
    from audit.models import Action, Resultat
    from audit.services import record
    from core.http import forbidden
    record(Action.REFUS_ACCES, request=request, resultat=Resultat.REFUS, objet_type=objet_type,
           details={"motif": "fichier_non_valide", "route": getattr(request.resolver_match, "url_name", "") or ""})
    return forbidden(request, "Ce fichier n'est pas disponible : il est en attente d'analyse ou a été refusé.")
