"""Mesure de performance locale, avant et après une modification de l'interface, dans le MÊME environnement.

Usage (depuis la racine du dépôt) :
    NODE_PATH=<node_modules avec puppeteer-core> PYTHONPATH=. python docs/ux/verification/mesure_performance.py <sortie.json> [étiquette]
Variables : NODE_PATH (dossier `node_modules` contenant `puppeteer-core`, à installer HORS du dépôt : `npm install puppeteer-core`), CHROME_BIN facultative.

Pour chaque page d'une liste fixe (gérant, base de démonstration fictive en mémoire), `mesure_performance.mjs` ouvre la page 5 fois dans Chromium à 1 024 px
(document de premier niveau : seul cas où LCP et CLS sont exposés) et relève, par la médiane : First Contentful Paint, Largest Contentful Paint,
Cumulative Layout Shift, DOMContentLoaded et load ; ce script y ajoute le poids des ressources statiques que la page charge (octets sur disque).

Limites, à lire avant de citer un chiffre : ressources en fichiers locaux (aucun réseau, aucune compression), une seule machine, Chromium seulement ;
ce sont des mesures de laboratoire COMPARABLES entre elles, pas des données de terrain (pas de 75e centile d'utilisateurs). Les objectifs LCP ≤ 2,5 s,
INP ≤ 200 ms, CLS ≤ 0,1 ne se vérifient sur le terrain qu'avec des données réelles ; INP n'est pas mesuré ici.
"""
import json
import os
import re
import subprocess
import sys
import urllib.parse
from pathlib import Path

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "src.settings")
os.environ["DJANGO_DEBUG"] = "true"
sys.path.insert(0, os.getcwd())

import django  # noqa: E402

django.setup()

from django.conf import settings  # noqa: E402
from django.contrib.auth import get_user_model  # noqa: E402
from django.contrib.staticfiles import finders  # noqa: E402
from django.db import connection  # noqa: E402
from django.test import Client  # noqa: E402
from django.test.utils import setup_test_environment  # noqa: E402
from django.urls import reverse  # noqa: E402

from core.demo import graine  # noqa: E402
from core.models import Role  # noqa: E402

PAGES = (("accueil", "index_annones"), ("liste des mandats", "liste_mandat"), ("formulaire de mandat", "add_mandat_reg"),
         ("liste des prêts", "list_prets"), ("simulation de prêt", "index_md_finance"), ("équipe", "equipe_membres"))
REPETITIONS = 5
CHROME = os.environ.get("CHROME_BIN", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
def vers_fichiers_locaux(html: str) -> str:
    def localiser(m):
        chemin = finders.find(urllib.parse.unquote(m.group(2)))
        return f'{m.group(1)}file://{chemin.replace("@", "%40")}"' if chemin else m.group(0)
    return re.sub(r'((?:href|src)=")' + re.escape(settings.STATIC_URL) + r'([^"]+)"', localiser, html)


def poids_des_ressources(html: str) -> dict:
    """Octets sur disque des feuilles, scripts et polices que la page référence (et des polices appelées par ses feuilles)."""
    total = {"css": 0, "js": 0, "polices": 0}
    vus = set()
    for chemin in re.findall(r'(?:href|src)="file://([^"]+)"', html):
        chemin = urllib.parse.unquote(chemin)
        if chemin in vus or not os.path.exists(chemin):
            continue
        vus.add(chemin)
        taille = os.path.getsize(chemin)
        if chemin.endswith(".css"):
            total["css"] += taille
            texte = Path(chemin).read_text(errors="ignore")
            for police in re.findall(r"url\(['\"]?([^'\")]+\.woff2)['\"]?\)", texte):
                cible = os.path.normpath(os.path.join(os.path.dirname(chemin), police))
                if cible not in vus and os.path.exists(cible):
                    vus.add(cible)
                    total["polices"] += os.path.getsize(cible)
        elif chemin.endswith(".js"):
            total["js"] += taille
        elif chemin.endswith(".woff2"):                      # police référencée directement (préchargement)
            total["polices"] += taille
    return total


def main(sortie_json: Path, etiquette: str) -> int:
    if not Path(CHROME).exists():
        print(f"Navigateur introuvable ({CHROME}) : définir CHROME_BIN.", file=sys.stderr)
        return 2
    setup_test_environment()
    settings.ALLOWED_HOSTS = ["*"]
    connection.creation.create_test_db(verbosity=0)
    dossier = sortie_json.parent / f"{sortie_json.stem}-pages"
    resultats = []
    try:
        graine.semer(ecrire=lambda *_args, **_kw: None, choisi="Essai-mesure-Xq9-performance")
        gerant = get_user_model().objects.filter(membre__role=Role.GERANT).order_by("pk").first()
        client = Client()
        client.force_login(gerant)
        dossier.mkdir(parents=True, exist_ok=True)
        a_mesurer = []
        for libelle, nom in PAGES:
            html = vers_fichiers_locaux(client.get(reverse(nom)).content.decode())
            fichier = dossier / f"{nom}.html"
            fichier.write_text(html, encoding="utf-8")
            a_mesurer.append({"libelle": libelle, "fichier": str(fichier), "ressources": poids_des_ressources(html)})
        entree = dossier / "pages.json"
        entree.write_text(json.dumps(a_mesurer), encoding="utf-8")
        brut = dossier / "mesures.json"
        try:
            subprocess.run(["node", str(Path(__file__).with_suffix(".mjs")), str(entree), str(brut)], check=True, timeout=600,
                           env={**os.environ, "CHROME_BIN": CHROME})
            mesures = {m["libelle"]: m for m in json.loads(brut.read_text(encoding="utf-8"))}
        except (OSError, subprocess.SubprocessError, json.JSONDecodeError) as erreur:
            print(f"Mesure impossible : {erreur} (NODE_PATH doit désigner un dossier node_modules contenant puppeteer-core).", file=sys.stderr)
            return 2
        for page in a_mesurer:
            resultats.append({**mesures[page["libelle"]], "ressources_octets": page["ressources"]})
    finally:
        connection.creation.destroy_test_db(":memory:", verbosity=0)
    sortie_json.write_text(json.dumps({"etiquette": etiquette, "navigateur": CHROME, "resultats": resultats}, ensure_ascii=False, indent=1), encoding="utf-8")
    for r in resultats:
        o = r["ressources_octets"]
        print(f"{r['libelle']:22} FCP {r['fcp_ms']} ms  LCP {r['lcp_ms']} ms  CLS {r['cls']}  load {r['load_ms']} ms  css {o['css']} o  js {o['js']} o  polices {o['polices']} o")
    return 0


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    sys.exit(main(Path(sys.argv[1]), sys.argv[2] if len(sys.argv) == 3 else "mesure"))
