"""Synthèse mécanique des entretiens de terrain (docs/entretiens/GRILLE_NOTES_ET_SYNTHESE.md).

Lit le suivi des entretiens (CSV, une ligne par entretien, voir docs/entretiens/suivi_entretiens.csv) et applique la règle de la
trame (docs/entretiens/TRAME_ENTRETIEN_PHASE6.md) :
- une hypothèse écartée par au moins la moitié des personnes interrogées : corriger le module avant tout nouveau développement ;
- une tâche hors des cinq modules citée par au moins la moitié : prochain module candidat ;
- moins de 5 entretiens : aucune décision.
Le dénominateur est le nombre d'entretiens (consentement « oui »), pas le nombre de réponses : un « sans avis » ne fait pas monter
la part des refus. Ce script calcule ; la décision reste celle du responsable humain.

Usage : python scripts/synthese_entretiens.py docs/entretiens/suivi_entretiens.csv
Code de sortie : 0 synthèse faite, 1 fichier invalide, 2 fichier illisible ou absent.
"""
import csv
import sys
import unicodedata
from collections import Counter
from pathlib import Path

NOMBRE_HYPOTHESES = 20
HYPOTHESES = [f"H{n}" for n in range(1, NOMBRE_HYPOTHESES + 1)]
MINIMUM_ENTRETIENS = 5
COLONNES = (["entretien", "date", "profil", "taille", "outil_actuel", "consentement"] + HYPOTHESES
            + ["tache_hors_modules", "utiliserait_demain", "bloquerait", "pret_essai", "prix_ordre_grandeur",
               "remarque_juridique", "promesse_faite"])
CONFIRMEE, CORRIGEE, ECARTEE, SANS_AVIS = "C", "M", "E", "-"
CODES_REPONSE = (CONFIRMEE, CORRIGEE, ECARTEE, SANS_AVIS)
OUI = "oui"
PREMIERE_LIGNE_DE_DONNEES = 2  # la ligne 1 du fichier est l'en-tête


class SyntheseError(Exception):
    """Fichier absent, illisible ou invalide : le message dit quoi corriger, jamais le contenu d'une réponse."""


def _lire(chemin):
    try:
        with Path(chemin).open(encoding="utf-8", newline="") as source:
            lecteur = csv.DictReader(source)
            manquantes = [c for c in COLONNES if c not in (lecteur.fieldnames or [])]
            if manquantes:
                raise SyntheseError(f"Colonnes manquantes dans le suivi : {', '.join(manquantes)}.")
            return list(lecteur)
    except FileNotFoundError:
        raise SyntheseError(f"Fichier introuvable : {chemin}") from None
    except UnicodeDecodeError:
        raise SyntheseError(f"Le fichier {chemin} n'est pas un texte UTF-8 valide.") from None
    except (OSError, csv.Error) as erreur:
        raise SyntheseError(f"Lecture impossible de {chemin} : {erreur.__class__.__name__}.") from None


def _verifier(lignes):
    for position, ligne in enumerate(lignes, start=PREMIERE_LIGNE_DE_DONNEES):
        for hypothese in HYPOTHESES:
            if (ligne.get(hypothese) or SANS_AVIS).strip() not in CODES_REPONSE:
                raise SyntheseError(f"Réponse invalide à la ligne {position}, colonne {hypothese} "
                                    f"(attendu : {', '.join(CODES_REPONSE)}).")


def _normaliser(tache):
    return " ".join((tache or "").lower().split())


def _cle(tache):
    """Clé de comparaison : sans accents ni majuscules, pour que « Régularisation » et « regularisation » soient la même tâche."""
    decomposee = unicodedata.normalize("NFKD", tache)
    return "".join(c for c in decomposee if not unicodedata.combining(c))


def _decision(compte, entretiens, decidable):
    if not decidable:
        return f"aucune décision : moins de {MINIMUM_ENTRETIENS} entretiens"
    if compte[ECARTEE] * 2 >= entretiens:
        return "écartée par au moins la moitié : corriger le module avant tout nouveau développement"
    if compte[CONFIRMEE] + compte[CORRIGEE] + compte[ECARTEE] == 0:
        return "pas d'avis recueilli : à reposer"
    return "à conserver (voir les corrections demandées)" if compte[CORRIGEE] else "à conserver"


def synthetiser(chemin):
    """Rapport (dictionnaire) calculé sur les entretiens dont la personne a consenti aux notes."""
    lignes = _lire(chemin)
    _verifier(lignes)
    retenues = [ligne for ligne in lignes if (ligne.get("consentement") or "").strip().lower() == OUI]
    if not retenues:
        raise SyntheseError("Aucun entretien avec consentement : rien à synthétiser.")
    entretiens = len(retenues)
    decidable = entretiens >= MINIMUM_ENTRETIENS
    hypotheses = []
    for numero in HYPOTHESES:
        compte = Counter((ligne.get(numero) or SANS_AVIS).strip() for ligne in retenues)
        hypotheses.append({
            "numero": numero, "confirmees": compte[CONFIRMEE], "corrigees": compte[CORRIGEE], "ecartees": compte[ECARTEE],
            "sans_avis": entretiens - compte[CONFIRMEE] - compte[CORRIGEE] - compte[ECARTEE],
            "decision": _decision(compte, entretiens, decidable)})
    saisies = [_normaliser(ligne.get("tache_hors_modules")) for ligne in retenues]
    taches = Counter(_cle(t) for t in saisies if t)
    affichage = {}
    for tache in saisies:
        if tache:
            affichage.setdefault(_cle(tache), tache)  # la première forme saisie sert d'intitulé
    citees = [{"tache": affichage[cle], "citations": nombre} for cle, nombre in taches.most_common()]
    candidats = [t for t in citees if decidable and t["citations"] * 2 >= entretiens]
    return {
        "entretiens": entretiens, "decidable": decidable, "hypotheses": hypotheses, "modules_candidats": candidats,
        "autres_taches": [t for t in citees if t not in candidats],
        "remarques_juridiques": sum(1 for ligne in retenues if (ligne.get("remarque_juridique") or "").strip().lower() == OUI),
        "promesses": sum(1 for ligne in retenues if (ligne.get("promesse_faite") or "").strip().lower() == OUI)}


def formater(rapport):
    """Texte lisible : les hypothèses écartées d'abord (les refus sont rares et précieux), puis le reste."""
    lignes = [f"Synthèse de {rapport['entretiens']} entretien(s)"
              + ("" if rapport["decidable"] else f" : moins de {MINIMUM_ENTRETIENS}, aucune décision possible"), ""]
    ordre = sorted(rapport["hypotheses"], key=lambda h: (-h["ecartees"], -h["corrigees"], int(h["numero"][1:])))
    lignes.append("| Hypothèse | Confirmée | Corrigée | Écartée | Sans avis | Décision |")
    lignes.append("|---|---|---|---|---|---|")
    lignes += [f"| {h['numero']} | {h['confirmees']} | {h['corrigees']} | {h['ecartees']} | {h['sans_avis']} | {h['decision']} |"
               for h in ordre]
    lignes.append("")
    if rapport["modules_candidats"]:
        lignes.append("Prochain module candidat (cité par au moins la moitié) :")
        lignes += [f"- {t['tache']} ({t['citations']} citations)" for t in rapport["modules_candidats"]]
    if rapport["autres_taches"]:
        lignes.append("Autres tâches citées hors des cinq modules :")
        lignes += [f"- {t['tache']} ({t['citations']})" for t in rapport["autres_taches"]]
    if rapport["remarques_juridiques"]:
        lignes.append(f"{rapport['remarques_juridiques']} remarque(s) d'ordre légal : les transmettre à un juriste avant tout usage réel.")
    if rapport["promesses"]:
        lignes.append(f"ATTENTION : {rapport['promesses']} promesse(s) faite(s) pendant les entretiens : à relire avec le responsable.")
    lignes.append("Cette synthèse calcule la règle de la trame ; la décision reste celle du responsable humain.")
    return "\n".join(lignes)


def main(argv=None):
    arguments = sys.argv[1:] if argv is None else argv
    if len(arguments) != 1:
        print("Usage : python scripts/synthese_entretiens.py SUIVI.csv", file=sys.stderr)
        return 2
    try:
        rapport = synthetiser(arguments[0])
    except SyntheseError as erreur:
        print(f"Erreur : {erreur}", file=sys.stderr)
        illisible = "introuvable" in str(erreur) or "Lecture impossible" in str(erreur) or "UTF-8" in str(erreur)
        return 2 if illisible else 1
    print(formater(rapport))
    return 0


if __name__ == "__main__":
    sys.exit(main())
