"""Écriture dans le journal d'authentification. Une panne d'écriture est journalisée, elle ne bloque pas l'utilisateur ; jamais de secret ici."""
import hashlib
import logging

from audit.services import adresse_du_client
from identites.models import EvenementIdentite, Resultat, TypeEvenement

journal = logging.getLogger("identites")


def empreinte_sujet(sujet: str) -> str:
    return hashlib.sha256(sujet.encode()).hexdigest()[:16] if sujet else ""


def consigner(type_: str, resultat: str, *, request=None, fournisseur: str = "", user=None, sujet: str = "", code: str = ""):
    type_, resultat = TypeEvenement(type_), Resultat(resultat)
    try:
        return EvenementIdentite.objects.create(
            type=type_, resultat=resultat, fournisseur=fournisseur,
            utilisateur_id=getattr(user, "pk", None), empreinte_sujet=empreinte_sujet(sujet), code=code[:64],
            adresse_ip=adresse_du_client(request) if request is not None else None)
    except Exception:  # noqa: BLE001 - le journal ne doit jamais casser une connexion
        journal.exception("écriture impossible dans le journal d'identité (type=%s)", type_)
        return None
