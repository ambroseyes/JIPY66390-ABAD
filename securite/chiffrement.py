"""Chiffrement du secret TOTP au repos (Fernet, clé dérivée par HKDF).

La clé vient de SECURITE_CLE_MFA si elle est définie (rotation indépendante), sinon de SECRET_KEY. Changer cette clé rend les
secrets existants illisibles : les comptes concernés doivent réenrôler leur second facteur (réinitialisation par l'opérateur).
"""
import base64

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from django.conf import settings

CONTEXTE = b"xxl-lockimmo/securite/totp/v1"


class SecretIllisibleError(Exception):
    """Le secret stocké ne se déchiffre pas avec la clé courante (clé changée ou donnée altérée)."""


def _fernet() -> Fernet:
    matiere = (getattr(settings, "SECURITE_CLE_MFA", "") or settings.SECRET_KEY).encode("utf-8")
    cle = HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=CONTEXTE).derive(matiere)
    return Fernet(base64.urlsafe_b64encode(cle))


def chiffrer(clair: str) -> str:
    return _fernet().encrypt(clair.encode("utf-8")).decode("ascii")


def dechiffrer(chiffre: str) -> str:
    try:
        return _fernet().decrypt(chiffre.encode("ascii")).decode("utf-8")
    except (InvalidToken, ValueError):
        raise SecretIllisibleError("secret TOTP illisible") from None
