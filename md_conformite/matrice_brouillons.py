"""Import en BROUILLON des règles périodiques que la matrice V2 retient.

Les données viennent du document `REGULATORY_MATRIX_PROPOSITION_V2_ANNOTATED.md` (copie fidèle, aucun texte juridique ajouté ici).
Ce document est une proposition NON validée par un juriste : tout est créé au statut brouillon, que le moteur ignore. Une règle
déjà présente (validée, retirée ou brouillon modifié à la main) n'est jamais touchée. Validation faite avant écriture : une erreur
dans une ligne n'écrit rien.
"""
import json
import logging
from dataclasses import dataclass
from pathlib import Path

from django.db import transaction

from md_conformite.models import PERIODICITE_MAXIMALE_EN_MOIS, RegleConformite

logger = logging.getLogger(__name__)

DONNEES = Path(__file__).resolve().parent / "donnees" / "matrice_v2_brouillons.json"
VERSION_INITIALE = 1
DECISION_RETENUE = "À RETENIR"
NIVEAUX_DE_VERIFICATION = "POS"
CHAMPS_TEXTE = ("code", "profil", "intitule", "depart_v1", "source_citee_v1", "verification_v1", "reserve_v1",
                "decision_v2", "correction_v2", "controles_v2")
CHAMPS_REQUIS = (*CHAMPS_TEXTE, "periodicite_mois")
LIMITES = {"code": 60, "profil": 100, "intitule": 200}
ENTETE_SOURCE = ("PROPOSITION NON VALIDÉ JURIDIQUEMENT (matrice V2). Texte non relu sur Légifrance : "
                 "le juriste lit les articles et remplit la source, la date de consultation et la validation.")


@dataclass(frozen=True)
class ResultatImport:
    creees: tuple
    deja_presentes: tuple


def lire_donnees(chemin=DONNEES):
    """Contenu du fichier de données, ou ValueError avec un message clair (jamais une trace brute)."""
    try:
        texte = Path(chemin).read_text(encoding="utf-8")
    except FileNotFoundError as erreur:
        raise ValueError("Fichier de données introuvable.") from erreur
    except (OSError, UnicodeDecodeError) as erreur:
        raise ValueError("Fichier de données illisible.") from erreur
    try:
        contenu = json.loads(texte)
    except json.JSONDecodeError as erreur:
        raise ValueError(f"Fichier de données : JSON invalide ({erreur.msg}, ligne {erreur.lineno}).") from erreur
    if not isinstance(contenu, dict):
        raise ValueError("Fichier de données : un objet JSON est attendu.")
    return contenu

def _verifier_regle(regle):
def _valider_regle(regle):

    """Lève ValueError si la ligne n'est pas importable ; renvoie sa clé (code, profil). Ne regarde rien d'autre que la ligne."""
    if not isinstance(regle, dict):
        raise ValueError("Une règle doit être un objet.")
    if "statut" in regle:
        raise ValueError(f"{regle.get('code')} : le fichier ne peut pas imposer de statut (tout est brouillon).")
    for champ in CHAMPS_REQUIS:
        if champ not in regle:
            raise ValueError(f"Règle sans le champ {champ}.")
    code = regle["code"]
    for champ in CHAMPS_TEXTE:
        if not isinstance(regle[champ], str):
            raise ValueError(f"{code} : le champ {champ} doit être un texte.")
    if not regle["source_citee_v1"].strip():
        raise ValueError(f"{code} : source citée vide.")
    if not regle["decision_v2"].startswith(DECISION_RETENUE):
        raise ValueError(f"{code} : décision V2 non retenue ({regle['decision_v2'][:40]}).")
    if not regle["verification_v1"][:1] or regle["verification_v1"][0] not in NIVEAUX_DE_VERIFICATION:
        raise ValueError(f"{code} : niveau de vérification inconnu.")
    periodicite = regle["periodicite_mois"]
    if isinstance(periodicite, bool) or not isinstance(periodicite, int) or not 1 <= periodicite <= PERIODICITE_MAXIMALE_EN_MOIS:
        raise ValueError(f"{code} : périodicité hors des limites (1 à {PERIODICITE_MAXIMALE_EN_MOIS} mois).")
    for champ, maximum in LIMITES.items():
        if not regle[champ].strip() or len(regle[champ]) > maximum:
            raise ValueError(f"{code} : {champ} vide ou de plus de {maximum} caractères.")
    return code, regle["profil"]

def verifier_contenu(contenu):
def valider_contenu(contenu):
    """Valide tout le contenu avant la moindre écriture ; renvoie la liste des règles."""
    if not isinstance(contenu, dict):
        raise ValueError("Fichier de données : un objet est attendu.")
    if "non validée" not in str(contenu.get("avertissement", "")).lower():
        raise ValueError("Fichier de données sans l'avertissement « non validée juridiquement » : refusé.")
    regles = contenu.get("regles")
    if not isinstance(regles, list) or not regles:
        raise ValueError("Fichier de données sans liste de règles.")
    cles = [_valider_regle(regle) for regle in regles]
    cles = [_verifier_regle(regle) for regle in regles]
    for cle in cles:
        if cles.count(cle) > 1:
            raise ValueError(f"{cle[0]} : doublon pour ce profil.")
    return regles


def composer_source(regle):
    """Texte du champ « source » d'un brouillon : en-tête de non-validation, citation, niveau de vérification, décision et réserves V2."""
    return "\n".join((
        ENTETE_SOURCE,
        f"Source citée (V1) : {regle['source_citee_v1']}",
        f"Niveau de vérification V1 : {regle['verification_v1']}",
        f"Point de départ proposé : {regle['depart_v1']}",
        f"Réserve V1 : {regle['reserve_v1']}",
        f"Décision V2 : {regle['decision_v2']}",
        f"Correction V2 : {regle['correction_v2']}",
        f"Contrôles requis V2 : {regle['controles_v2']}",
    ))


def importer_brouillons(contenu, *, a_blanc=False):
    """Crée en brouillon les règles absentes. Renvoie ce qui a été (ou serait) créé et ce qui existait déjà."""
    regles = valider_contenu(contenu)
    regles = verifier_contenu(contenu)
    creees, presentes = [], []
    with transaction.atomic():
        for regle in regles:
            cle = (regle["code"], regle["profil"])
            if RegleConformite.objects.filter(code=regle["code"], profil=regle["profil"], version=VERSION_INITIALE).exists():
                presentes.append(cle)
                continue
            creees.append(cle)
            if a_blanc:
                continue
            RegleConformite(code=regle["code"], profil=regle["profil"], version=VERSION_INITIALE, intitule=regle["intitule"],
                            periodicite_mois=regle["periodicite_mois"], source=composer_source(regle),
                            statut=RegleConformite.BROUILLON, fictive=False).save()
    return ResultatImport(creees=tuple(creees), deja_presentes=tuple(presentes))
