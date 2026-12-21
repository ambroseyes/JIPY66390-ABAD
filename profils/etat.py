"""État du profil exposé aux autres modules : `etat_profil(user)`.

INCOMPLETE / COMPLETE se déduisent de la complétude ; PENDING_VERIFICATION et SUSPENDED viennent du statut explicite du profil, qui l'emporte.
Défaut sûr : sans profil, utilisateur anonyme ou statut inconnu, l'état est INCOMPLETE (jamais COMPLETE par erreur).
Un profil SUSPENDED ne bloque pas la LECTURE de ses données (portabilité, accès de la personne) : ce sont les autres agents qui décident, d'après cet état, d'autoriser ou non une opération.
"""
from enum import StrEnum

from profils.completude import progression
from profils.models import ProfilUtilisateur, StatutProfil


class EtatProfil(StrEnum):
    INCOMPLETE = "INCOMPLETE"
    PENDING_VERIFICATION = "PENDING_VERIFICATION"
    COMPLETE = "COMPLETE"
    SUSPENDED = "SUSPENDED"


def deriver_etat(statut: str, complet: bool) -> EtatProfil:
    """Pur : statut explicite d'abord (SUSPENDED avant PENDING_VERIFICATION), sinon la complétude."""
    if statut == StatutProfil.SUSPENDU:
        return EtatProfil.SUSPENDED
    if statut == StatutProfil.EN_VERIFICATION:
        return EtatProfil.PENDING_VERIFICATION
    if statut == "" and complet:
        return EtatProfil.COMPLETE
    return EtatProfil.INCOMPLETE


def etat_profil(user) -> EtatProfil:
    """Lecture seule : ne crée jamais de profil."""
    if user is None or not getattr(user, "pk", None):
        return EtatProfil.INCOMPLETE
    statut = ProfilUtilisateur.objects.filter(user=user).values_list("statut", flat=True).first() or ""
    return deriver_etat(statut, progression(user).complet)
