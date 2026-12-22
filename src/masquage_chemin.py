"""SEC-06 : masquage des jetons portés par le chemin d'une requête (journaux gunicorn et logger Django `django.request`).

Aucun import Django ni gunicorn ici : le module sert au logger gunicorn (`src.journal_gunicorn`) et au filtre de journalisation
déclaré dans LOGGING. Les motifs sont explicites, un par route à jeton déclarée dans les `urls.py` :

    invitation/<jeton>/                                   core/urls.py
    portail/<jeton>/ et portail/<jeton>/documents/<pk>/   md_locative/urls.py
    reinitialiser-mot-de-passe/<uidb64>/<token>/          accounts/urls.py
    compte/organisation/rejoindre/<jeton>/                comptes/urls.py

Toute nouvelle route portant un secret doit être ajoutée à MOTIFS_SENSIBLES.
"""
import logging
import re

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


_CHEMIN_DANS_UN_TEXTE = re.compile(r"/[^\s'\"<>]*")


def masquer_texte(texte):
    """Masque chaque chemin sensible contenu dans un texte libre (message de journal) ; le reste est conservé."""
    return _CHEMIN_DANS_UN_TEXTE.sub(lambda trouve: masquer_chemin(trouve.group(0)), texte)


_CHAMPS_STANDARD = frozenset(logging.LogRecord("x", 0, "x", 0, "x", (), None).__dict__) | {"message", "asctime"}
_TYPES_SIMPLES = (int, float, bool, bytes, type(None))


def _masquer_valeur(valeur):
    """Texte : chemins masqués. Objet (requête Django...) : sa représentation, si elle contient un chemin sensible. Le reste est conservé."""
    if isinstance(valeur, str):
        return masquer_texte(valeur)
    if isinstance(valeur, _TYPES_SIMPLES + (dict, list, tuple)):
        return valeur
    texte = str(valeur)
    masque = masquer_texte(texte)
    return valeur if masque == texte else masque


class FiltreChemin(logging.Filter):
    """Filtre de journalisation : masque les chemins sensibles dans le message, les arguments textuels et les champs additionnels
    (`extra.request` contient « <WSGIRequest: GET '/portail/<jeton>/'> »). Ne supprime jamais un enregistrement."""

    def filter(self, record):
        if isinstance(record.msg, str):
            record.msg = masquer_texte(record.msg)
        if isinstance(record.args, tuple):
            record.args = tuple(masquer_texte(argument) if isinstance(argument, str) else argument for argument in record.args)
        for cle in [cle for cle in vars(record) if cle not in _CHAMPS_STANDARD]:
            setattr(record, cle, _masquer_valeur(getattr(record, cle)))
        return True
