"""Journaux structurés : une ligne JSON par événement, corrélée par un identifiant de requête, sans secret.

L'identifiant vient de l'en-tête `X-Request-ID` s'il est sûr (lettres, chiffres, `_`, `-`, 8 à 64 caractères), sinon il est généré : jamais de
saut de ligne ni de contenu libre dans un journal (injection de journal). Les champs dont le nom évoque un secret sont masqués.
"""
import contextvars
import json
import logging
import re
import uuid
from datetime import datetime, timezone

_IDENTIFIANT = contextvars.ContextVar("requete_id", default="-")
IDENTIFIANT_VALIDE = re.compile(r"\A[A-Za-z0-9_-]{8,64}\Z")
CHAMPS_STANDARD = frozenset(logging.LogRecord("x", 0, "x", 0, "x", (), None).__dict__) | {"message", "asctime"}
CHAMPS_SECRETS = re.compile(r"pass|token|secret|authorization|cookie|cle_|key|jeton", re.IGNORECASE)
MASQUE = "***"


def identifiant_courant() -> str:
    return _IDENTIFIANT.get()


def assainir_identifiant(valeur) -> str:
    """Renvoie `valeur` si elle est sûre, sinon un nouvel identifiant aléatoire."""
    if isinstance(valeur, str) and IDENTIFIANT_VALIDE.match(valeur):
        return valeur
    return uuid.uuid4().hex


def fixer_identifiant(valeur: str):
    return _IDENTIFIANT.set(valeur)


def oublier_identifiant(jeton) -> None:
    _IDENTIFIANT.reset(jeton)


class FormatJson(logging.Formatter):
    """Une ligne JSON par enregistrement ; les champs additionnels dont le nom évoque un secret sont masqués."""

    def format(self, record: logging.LogRecord) -> str:
        ligne = {
            "horodatage": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(timespec="milliseconds"),
            "niveau": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "requete_id": identifiant_courant(),
        }
        if record.exc_info:
            ligne["exception"] = self.formatException(record.exc_info)
        extras = {cle: (MASQUE if CHAMPS_SECRETS.search(cle) else valeur)
                  for cle, valeur in record.__dict__.items() if cle not in CHAMPS_STANDARD}
        if extras:
            ligne["extra"] = extras
        return json.dumps(ligne, ensure_ascii=False, default=str)
