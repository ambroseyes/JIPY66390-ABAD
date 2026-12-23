"""TOTP (RFC 6238, fondé sur HOTP RFC 4226) en bibliothèque standard : HMAC-SHA1, pas de 30 s, 6 chiffres, fenêtre de ±1 pas.

Aucune dépendance ajoutée. Les comparaisons sont à temps constant. Le secret n'apparaît jamais dans un message d'erreur.
"""
import base64
import hmac
import secrets
import struct
import time
from urllib.parse import quote

PAS_SECONDES = 30
CHIFFRES = 6
FENETRE = 1                  # tolère un pas de décalage d'horloge de chaque côté
OCTETS_SECRET = 20           # 160 bits, recommandation de la RFC 4226


def generer_secret() -> str:
    """Secret aléatoire en base32 (alphabet des applications d'authentification), sans remplissage."""
    return base64.b32encode(secrets.token_bytes(OCTETS_SECRET)).decode("ascii").rstrip("=")


def _cle(secret_b32: str) -> bytes:
    remplissage = "=" * (-len(secret_b32) % 8)
    return base64.b32decode(secret_b32.upper() + remplissage, casefold=True)


def code_au_pas(secret_b32: str, pas: int, chiffres: int = CHIFFRES, algorithme: str = "sha1") -> str:
    condense = hmac.new(_cle(secret_b32), struct.pack(">Q", pas), algorithme).digest()
    decalage = condense[-1] & 0x0F
    entier = struct.unpack(">I", condense[decalage:decalage + 4])[0] & 0x7FFFFFFF
    return str(entier % 10 ** chiffres).zfill(chiffres)


def pas_courant(maintenant: float | None = None) -> int:
    return int((time.time() if maintenant is None else maintenant) // PAS_SECONDES)


def verifier(secret_b32: str, code: str, *, maintenant: float | None = None, apres_pas: int | None = None) -> int | None:
    """Le pas qui correspond au code, ou None. `apres_pas` : pas déjà consommé ; un pas inférieur ou égal est refusé (rejeu)."""
    saisi = (code or "").strip().replace(" ", "")
    if len(saisi) != CHIFFRES or not (saisi.isascii() and saisi.isdigit()):
        return None
    courant = pas_courant(maintenant)
    trouve = None
    for pas in range(courant - FENETRE, courant + FENETRE + 1):    # toute la fenêtre est évaluée : durée indépendante du résultat
        if hmac.compare_digest(code_au_pas(secret_b32, pas), saisi) and (apres_pas is None or pas > apres_pas):
            trouve = pas
    return trouve


def uri_de_provisionnement(secret_b32: str, compte: str, emetteur: str) -> str:
    """URI `otpauth://` à saisir ou scanner dans l'application d'authentification (le secret y figure : ne jamais la journaliser)."""
    etiquette = quote(f"{emetteur}:{compte}")
    return f"otpauth://totp/{etiquette}?secret={secret_b32}&issuer={quote(emetteur)}&algorithm=SHA1&digits={CHIFFRES}&period={PAS_SECONDES}"
