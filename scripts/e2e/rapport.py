"""Mise en forme du résultat : uniquement ce qui a été mesuré dans cette exécution."""
from collections import defaultdict
from datetime import date

from mesures import LARGEURS
from parcours import ordre_clavier_attendu


def toutes_les_mesures(resultats):
    return [*resultats["publiques"], *resultats["connectees"]]


def tout_conforme(resultats):
    return all(m.conforme for m in toutes_les_mesures(resultats)) and ordre_clavier_attendu(resultats["clavier"])


def _symbole(mesure):
    return "OK" if mesure.conforme else "KO"


def tableau_pages(mesures):
    """Une ligne par page, une colonne par largeur ; le détail des écarts suit dans `anomalies`."""
    par_page = defaultdict(dict)
    for m in mesures:
        par_page[(m.libelle, m.url)][m.largeur] = m
    lignes = ["| Page | URL | HTTP | Titre | h1 | " + " | ".join(f"{w} px" for w in LARGEURS) + " |", "|---|---|---|---|---|" + "---|" * len(LARGEURS)]
    for (libelle, url), parlargeur in par_page.items():
        premiere = parlargeur[LARGEURS[0]]
        h1 = premiere.h1_visibles[0] if premiere.a_un_h1 else "AUCUN"
        lignes.append(f"| {libelle} | `{url}` | {premiere.statut} | {premiere.titre!r} | {h1!r} | " + " | ".join(_symbole(parlargeur[w]) for w in LARGEURS) + " |")
    return lignes


def anomalies(mesures):
    lignes = []
    for m in mesures:
        for a in m.anomalies:
            lignes.append(f"- `{m.url}` à {m.largeur} px : {a}")
    return lignes or ["- Aucune anomalie mesurée sur les pages ci-dessus."]


def clavier(suite):
    lignes = ["| # | Élément | name | focus visible (:focus-visible) | contour | ombre |", "|---|---|---|---|---|---|"]
    for i, e in enumerate(suite, 1):
        lignes.append(f"| {i} | `{e['balise']}` {e['texte']!r} | {e['nom'] or '—'} | {e['focus_visible']} | {e['contour']} | {e['ombre']} |")
    verdict = "conforme" if ordre_clavier_attendu(suite) else "NON conforme"
    return [*lignes, "", f"Ordre e-mail → mot de passe → bouton : **{verdict}**."]


def controle(mesure):
    detecte = bool(mesure.anomalies) and not mesure.titre_sans_balise and not mesure.a_un_h1 and not mesure.sans_debordement and not mesure.sans_erreur_console
    lignes = [f"Page fabriquée avec `set_content` : détection de {'TOUS' if detecte else 'PAS tous'} les défauts introduits (titre à balise, h1 absent, débordement, erreur console).", ""]
    return [*lignes, *[f"- {a}" for a in mesure.anomalies]]


def markdown(resultats, version_navigateur, captures):
    """Rapport complet (sortie standard et docs/transformation/E2E_RESULTATS.md)."""
    publiques, connectees = resultats["publiques"], resultats["connectees"]
    sortie = [
        "# Résultats E2E navigateur (exécution réelle)", "",
        f"- Date : {date.today().isoformat()}",
        f"- Navigateur : Chromium {version_navigateur}, headless, via Playwright ; largeurs mesurées : {', '.join(map(str, LARGEURS))} px",
        "- Serveur : `runserver` Django (DEBUG) sur 127.0.0.1, port libre, SQLite temporaire supprimée à la fin",
        f"- Captures (non versionnées) : `{captures}`", "",
        "Rejouer : `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python scripts/e2e/lancer.py --rapport docs/transformation/E2E_RESULTATS.md`", "",
        "## Parcours", "", *[f"- **{nom}** : {detail}" for nom, detail in resultats["etapes"]], "",
        "## Pages publiques", "", *tableau_pages(publiques), "",
        "## Pages d'un compte connecté", "", *tableau_pages(connectees), "",
        "## Anomalies (preuves)", "", *anomalies(toutes_les_mesures(resultats)), "",
        "## Contrôle négatif (les mesures détectent-elles un défaut ?)", "", *controle(resultats["controle"]), "",
        "## Clavier sur la page de connexion", "", *clavier(resultats["clavier"]), "",
    ]
    return "\n".join(sortie)
