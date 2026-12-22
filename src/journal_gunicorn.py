"""SEC-06 : journal d'accès gunicorn sans jeton dans le chemin.

Un format gunicorn ne peut pas masquer une partie du chemin ; ce module fournit donc une classe de journal
(`--logger-class src.journal_gunicorn.Logger`) qui remplace les segments sensibles dans les atomes `U` (PATH_INFO)
et `r` (ligne de requête). Les motifs sont explicites, un par route à jeton déclarée dans les `urls.py` :

    invitation/<jeton>/                                   core/urls.py
    portail/<jeton>/ et portail/<jeton>/documents/<pk>/   md_locative/urls.py
    reinitialiser-mot-de-passe/<uidb64>/<token>/          accounts/urls.py
    compte/organisation/rejoindre/<jeton>/                comptes/urls.py

Toute nouvelle route portant un secret doit être ajoutée à MOTIFS_SENSIBLES (un test le rappelle). Aucun import Django ici.
"""
import re

from gunicorn.glogging import Logger as LoggerGunicorn

MASQUE = "<masqué>"
SEGMENT = r"[^/?#]+"

def _motif(prefixe, secrets_apres, exclusion=""):
    """(motif, remplacement) : le préfixe est conservé, les `secrets_apres` segments suivants deviennent MASQUE."""
    segments = "/".join([SEGMENT] * secrets_apres)
    motif = re.compile("^%s%s%s" % (re.escape(prefixe), exclusion, segments))
    return motif, prefixe + "/".join([MASQUE] * secrets_apres)


# « reinitialiser-mot-de-passe/fait/ » n'est pas un secret : seul le motif à deux segments l'est.
MOTIFS_SENSIBLES = (
    _motif("/invitation/", 1),
    _motif("/portail/", 1),
    _motif("/compte/organisation/rejoindre/", 1),
    _motif("/reinitialiser-mot-de-passe/", 2, exclusion=r"(?!fait(?:/|$))"),
)
_LIGNE_REQUETE = re.compile(r"^(\S+ )(\S+)( .*)$")


def masquer_chemin(chemin):
    """Remplace par MASQUE les segments secrets d'un chemin ; tout autre chemin (static, vide, inattendu) reste tel quel."""
    if not isinstance(chemin, str):
        return "-" if chemin is None else str(chemin)
    for motif, remplacement in MOTIFS_SENSIBLES:
        if motif.match(chemin):
            return motif.sub(lambda _m, r=remplacement: r, chemin, count=1)
    return chemin


def _masquer_ligne_requete(ligne):
    """`GET /portail/xxx/?a=1 HTTP/1.1` -> chemin masqué, requête et protocole conservés."""
    trouve = _LIGNE_REQUETE.match(ligne) if isinstance(ligne, str) else None
    if not trouve:
        return ligne
    methode, cible, reste = trouve.groups()
    chemin, separateur, requete = cible.partition("?")
    return methode + masquer_chemin(chemin) + separateur + requete + reste


class Logger(LoggerGunicorn):
    """Logger gunicorn dont les atomes de chemin (U, r) sont masqués avant formatage."""

    def atoms(self, resp, req, environ, request_time):
        atomes = super().atoms(resp, req, environ, request_time)
        atomes["U"] = masquer_chemin(atomes.get("U"))
        atomes["r"] = _masquer_ligne_requete(atomes.get("r"))
        return atomes
