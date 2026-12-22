"""SEC-06 : journal d'accès gunicorn sans jeton dans le chemin (`--logger-class src.journal_gunicorn.Logger`).

Un format gunicorn ne peut pas masquer une partie du chemin : cette classe remplace les segments sensibles dans les atomes
`U` (PATH_INFO) et `r` (ligne de requête). La logique de masquage vit dans `src.masquage_chemin` (sans gunicorn ni Django).
"""
from gunicorn.glogging import Logger as LoggerGunicorn

from src.masquage_chemin import MASQUE, MOTIFS_SENSIBLES, _masquer_ligne_requete, masquer_chemin  # noqa: F401  (réexportés)


class Logger(LoggerGunicorn):
    """Logger gunicorn dont les atomes de chemin (U, r) sont masqués avant formatage."""

    def atoms(self, resp, req, environ, request_time):
        atomes = super().atoms(resp, req, environ, request_time)
        atomes["U"] = masquer_chemin(atomes.get("U"))
        atomes["r"] = _masquer_ligne_requete(atomes.get("r"))
        return atomes
