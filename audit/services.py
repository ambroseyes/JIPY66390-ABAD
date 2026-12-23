"""Service unique d'écriture dans la piste d'audit.

Une erreur d'écriture est journalisée (logger « audit ») et n'interrompt jamais l'action de l'utilisateur ;
un appel invalide (action inconnue, secret dans les détails) lève ValueError : c'est une erreur de
programmation, à corriger, pas une panne à absorber.
"""
import ipaddress
import logging

from django.conf import settings

from audit.models import Action, AuditEvent, Resultat
from core.journalisation import identifiant_courant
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


def _valid_address(raw):
    try:
        return str(ipaddress.ip_address(raw.strip())) if raw and raw.strip() else None
    except ValueError:
        return None


def adresse_du_client(request):
    """L'adresse du client. Derrière le proxy de confiance, la connexion vient toujours du proxy : on lit la DERNIÈRE valeur
    de X-Forwarded-For (celle qu'il a ajoutée ; ce que le client a écrit se trouve à sa gauche et reste ignoré)."""
    if request is None:
        return None
    if getattr(settings, "BEHIND_TLS_PROXY", False):
        forwarded = _valid_address((request.META.get("HTTP_X_FORWARDED_FOR") or "").split(",")[-1])
        if forwarded:
            return forwarded
    return _valid_address(request.META.get("REMOTE_ADDR") or "")


def _correlation_id():
    courant = identifiant_courant()
    return "" if courant in (None, "-") else str(courant)[:64]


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
            adresse_ip=adresse_du_client(request), details=details,
            correlation_id=_correlation_id(),
        )
    except Exception:  # noqa: BLE001 - toute panne d'écriture est journalisée, jamais propagée à l'utilisateur
        logger.exception("écriture dans la piste d'audit impossible (action=%s)", action)
        return None
