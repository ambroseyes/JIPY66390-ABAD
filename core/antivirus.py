"""Interface d'analyse antivirale des fichiers envoyés (SEC-12) : un POINT D'EXTENSION, DÉSACTIVÉ par défaut.

AUCUN moteur n'est installé sur la machine de développement ni livré avec l'application : tant que `ANTIVIRUS_BACKEND` est vide, aucune analyse
n'a lieu et personne ne doit le présenter comme une protection. Le contrôle des octets magiques, des archives et des contenus actifs
(`core.controle_contenu`) n'est PAS un antivirus.

Moteurs pris en charge (si présents) : `clamd` (protocole INSTREAM, TCP ou socket Unix) et `clamscan` (sous-processus, flux sur l'entrée standard).
Fail secure : si le moteur est configuré mais ne répond pas (ou répond autre chose que « OK » / « FOUND »), le verdict est INDISPONIBLE, jamais PROPRE ;
avec `ANTIVIRUS_FAIL_SECURE` (vrai par défaut) le fichier reste alors « en attente » (non téléchargeable) jusqu'à une nouvelle analyse
(`manage.py analyser_fichiers_en_attente`). Un fichier INFECTE est refusé à l'envoi.
"""
import logging
import socket
import struct
import subprocess
from enum import Enum

from django.conf import settings
from django.core.exceptions import ValidationError

journal = logging.getLogger(__name__)
EN_ATTENTE, VALIDE, REFUSE = "en_attente", "valide", "refuse"
STATUTS = [(EN_ATTENTE, "En attente d'analyse"), (VALIDE, "Validé"), (REFUSE, "Refusé")]
MESSAGE_INFECTE = "Le fichier a été refusé par l'analyse de sécurité."
TAILLE_BLOC = 64 * 1024
DELAI_SECONDES = 30


class Verdict(str, Enum):
    PROPRE = "propre"
    INFECTE = "infecte"
    INDISPONIBLE = "indisponible"        # moteur configuré mais sans réponse exploitable
    NON_CONFIGURE = "non_configure"      # aucun moteur : AUCUNE analyse n'a eu lieu


def _indisponible(moteur: str, cause: str) -> Verdict:
    """Verdict INDISPONIBLE, toujours journalisé : le moteur et le TYPE de l'erreur seulement (ni nom de fichier, ni contenu, ni chemin)."""
    journal.warning("analyse antivirale indisponible : moteur=%s cause=%s", moteur, cause)
    return Verdict.INDISPONIBLE


def moteur_actif() -> bool:
    return bool(getattr(settings, "ANTIVIRUS_BACKEND", ""))


def _verdict_clamd_reponse(reponse: bytes) -> Verdict:
    texte = reponse.strip(b"\x00\n ").decode("ascii", "replace")
    if texte.endswith("FOUND"):
        return Verdict.INFECTE
    if texte.endswith(": OK") or texte == "OK":
        return Verdict.PROPRE
    return Verdict.INDISPONIBLE


def _analyser_clamd(flux) -> Verdict:
    chemin = getattr(settings, "ANTIVIRUS_CLAMD_SOCKET", "")
    try:
        if chemin:
            connexion = socket.socket(socket.AF_UNIX)
            connexion.settimeout(DELAI_SECONDES)
            connexion.connect(chemin)
        else:
            connexion = socket.create_connection((getattr(settings, "ANTIVIRUS_CLAMD_HOTE", "127.0.0.1"),
                                                  getattr(settings, "ANTIVIRUS_CLAMD_PORT", 3310)), timeout=DELAI_SECONDES)
        with connexion:
            connexion.sendall(b"zINSTREAM\x00")
            flux.seek(0)
            while bloc := flux.read(TAILLE_BLOC):
                connexion.sendall(struct.pack(">I", len(bloc)) + bloc)
            connexion.sendall(struct.pack(">I", 0))
            reponse = b""
            while not reponse.endswith(b"\x00") and len(reponse) < 4096:
                morceau = connexion.recv(4096)
                if not morceau:
                    break
                reponse += morceau
        verdict = _verdict_clamd_reponse(reponse)
        return verdict if verdict != Verdict.INDISPONIBLE else _indisponible("clamd", "réponse inattendue")
    except (OSError, ValueError) as erreur:
        return _indisponible("clamd", type(erreur).__name__)
    finally:
        flux.seek(0)


def _analyser_clamscan(flux) -> Verdict:
    commande = getattr(settings, "ANTIVIRUS_CLAMSCAN_COMMANDE", "clamscan")
    try:
        flux.seek(0)
        resultat = subprocess.run([commande, "--no-summary", "-"], input=flux.read(), capture_output=True, timeout=DELAI_SECONDES, check=False)
    except (OSError, subprocess.SubprocessError, ValueError) as erreur:
        return _indisponible("clamscan", type(erreur).__name__)
    finally:
        flux.seek(0)
    verdict = {0: Verdict.PROPRE, 1: Verdict.INFECTE}.get(resultat.returncode)
    return verdict if verdict is not None else _indisponible("clamscan", f"code de sortie {resultat.returncode}")


MOTEURS = {"clamd": _analyser_clamd, "clamscan": _analyser_clamscan}


def analyser(flux) -> Verdict:
    """Verdict du moteur configuré pour `flux` (curseur remis à 0). Moteur inconnu : INDISPONIBLE (jamais PROPRE)."""
    nom = getattr(settings, "ANTIVIRUS_BACKEND", "")
    if not nom:
        return Verdict.NON_CONFIGURE
    moteur = MOTEURS.get(nom)
    return moteur(flux) if moteur else _indisponible(nom, "moteur inconnu")


def statut_pour(verdict: Verdict) -> str:
    """Statut de quarantaine d'un fichier DÉJÀ contrôlé (contenu) selon le verdict ; lève `ValidationError` s'il est infecté."""
    if verdict == Verdict.INFECTE:
        raise ValidationError(MESSAGE_INFECTE)
    if verdict == Verdict.INDISPONIBLE and getattr(settings, "ANTIVIRUS_FAIL_SECURE", True):
        return EN_ATTENTE
    return VALIDE


def statut_du_flux(flux) -> str:
    """Analyse `flux` et rend son statut ; sans moteur, « validé » (le contrôle de contenu a déjà eu lieu, aucune analyse antivirale n'a été faite)."""
    if not moteur_actif():
        return VALIDE
    deja = getattr(flux, "_statut_controle_memo", None) or getattr(getattr(flux, "file", None), "_statut_controle_memo", None)       # le validateur du formulaire puis `save()` voient le MÊME fichier : une seule analyse
    if deja is not None:
        return deja
    statut = statut_pour(analyser(flux))
    for support in (flux, getattr(flux, "file", None)):      # le champ de modèle ne garde que le fichier INTERNE du fichier envoyé
        try:
            support._statut_controle_memo = statut
        except AttributeError:
            pass
    return statut
