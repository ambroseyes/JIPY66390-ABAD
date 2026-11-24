"""Service unique d'écriture dans la piste d'audit.

Une erreur d'écriture est journalisée (logger « audit ») et n'interrompt jamais l'action de l'utilisateur ;
un appel invalide (action inconnue, secret dans les détails) lève ValueError : c'est une erreur de
programmation, à corriger, pas une panne à absorber.
"""
import ipaddress
import logging

from audit.models import Action, AuditEvent, Resultat
from core.services import organisation_de

logger = logging.getLogger(__name__)

# Fragments interdits dans les clés des détails : ni mot de passe, ni jeton, ni clé, ni secret.
FORBIDDEN_KEY_FRAGMENTS = ("password", "passwd", "mot_de_passe", "token", "jeton", "secret", "cle", "key")


def _check_details(details, path=""):
    if not isinstance(details, dict):
        raise ValueError("Les détails d'un événement d'audit doivent être un dictionnaire.")
    for key, value in details.items():
        lowered = str(key).lower()
        if any(fragment in lowered for fragment in FORBIDDEN_KEY_FRAGMENTS):
            raise ValueError(f"Clé interdite dans les détails d'audit : {path}{key!r} (pas de secret dans la piste).")
        if isinstance(value, dict):
            _check_details(value, f"{path}{key}.")


def _address(request):
    raw = (request.META.get("REMOTE_ADDR") or "").strip() if request is not None else ""
    try:
        return str(ipaddress.ip_address(raw)) if raw else None
    except ValueError:
        return None


def record(action, *, request=None, user=None, objet_type="", objet_id="", resultat=Resultat.SUCCES, details=None):
    """Ajoute un événement ; renvoie l'événement, ou None si l'écriture a échoué (erreur journalisée)."""
    action = Action(action)  # ValueError si inconnue
    resultat = Resultat(resultat)
    details = {} if details is None else details
    _check_details(details)

    actor = user
    if actor is None and request is not None:
        candidate = getattr(request, "user", None)
        actor = candidate if getattr(candidate, "is_authenticated", False) else None
    organisation = organisation_de(actor) if actor is not None else None
    try:
        return AuditEvent.objects.create(
            action=action, resultat=resultat,
            acteur_id=actor.pk if actor is not None else None,
            organisation_id=organisation.pk if organisation is not None else None,
            objet_type=str(objet_type), objet_id=str(objet_id),
            adresse_ip=_address(request), details=details,
        )
    except Exception:  # noqa: BLE001 - toute panne d'écriture est journalisée, jamais propagée à l'utilisateur
        logger.exception("écriture dans la piste d'audit impossible (action=%s)", action)
        return None
