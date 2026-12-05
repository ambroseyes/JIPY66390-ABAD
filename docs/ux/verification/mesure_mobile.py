"""Preuve de rendu sur petits écrans : mesure, dans un vrai navigateur, le défilement horizontal de la page et les cibles tactiles trop petites.

Usage (depuis la racine du dépôt) :
    PYTHONPATH=. python docs/ux/verification/mesure_mobile.py <dossier_de_sortie>
Variable facultative : CHROME_BIN (chemin de Chrome ou Chromium ; sinon l'emplacement habituel de macOS).

Parcourt le site comme un gérant sur la base de démonstration (fictive, en mémoire : aucune donnée réelle n'est lue ni écrite), garde une page par
motif d'adresse (les identifiants sont remplacés par N), puis mesure chaque page à 320, 375 et 768 px dans une iframe de la largeur exacte
(Chrome refuse les fenêtres très étroites). La page signale ses mesures à la page parente par `postMessage`.
Mesurés : `sw > w` (la page défile horizontalement : défaut) ; éléments dépassant du cadre hors d'un conteneur à défilement propre ; liens,
boutons et champs de moins de 44 px. Un élément en `position: absolute` n'est PAS rogné par un conteneur `overflow` non positionné : c'est la
cause du défaut trouvé sur les tableaux triables (voir docs/UX_DESIGN_SYSTEM.md, section 8).
Code de sortie : 0 si aucune page ne défile horizontalement et aucune cible n'est trop petite, 1 sinon, 2 en cas d'erreur d'environnement.
"""
import json
import os
import re
import secrets
import subprocess
import sys
import urllib.parse
from io import StringIO
from collections import deque
from datetime import date
from pathlib import Path

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "src.settings")
os.environ["DJANGO_DEBUG"] = "true"
sys.path.insert(0, os.getcwd())

import django  # noqa: E402

django.setup()

from django.conf import settings  # noqa: E402
from django.contrib.auth import get_user_model  # noqa: E402
from django.contrib.staticfiles import finders  # noqa: E402
from django.core.management import call_command  # noqa: E402
from django.core.files.uploadedfile import SimpleUploadedFile  # noqa: E402
from django.db import connection  # noqa: E402
from django.test import Client  # noqa: E402
from django.test.utils import setup_test_environment  # noqa: E402
from django.urls import reverse  # noqa: E402

from core.demo import graine  # noqa: E402
from core.models import DocumentJuridique, Role  # noqa: E402
from md_conformite.models import EcheanceConformite  # noqa: E402
from md_GED.models import FICHE_DOCUMENT  # noqa: E402

LARGEURS = (320, 375, 768)
LIMITE_PAGES = 400
# Pages que le parcours par liens n'atteint pas : elles dépendent de paramètres d'adresse (ici le résultat de la simulation d'un prêt)
PAGES_SUPPLEMENTAIRES = (("index_md_finance", "?montant=200000&taux=3&nb_mois=240&echeance_1er=2027-02-01"),)   # (nom de route, paramètres)
IGNORES = ("/logout", "/deconnexion", "/static/", "/media/", "/admin/")
LIEN = re.compile(r'href="(/[^"#]*)"')
CHROME = os.environ.get("CHROME_BIN", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
MESURE = """<script>addEventListener('load',()=>{const d=document.documentElement;
const dans=e=>{for(let p=e.parentElement;p;p=p.parentElement){const o=getComputedStyle(p).overflowX;if(o==='auto'||o==='scroll')return true}return false};
const sortent=[...document.querySelectorAll('body *')].filter(e=>{const r=e.getBoundingClientRect();return r.width>0&&r.right>d.clientWidth+1&&!dans(e)}).slice(0,4).map(e=>e.tagName.toLowerCase()+(e.className?'.'+String(e.className).split(' ')[0]:'')+'@'+Math.round(e.getBoundingClientRect().right));
const petits=[...document.querySelectorAll('a,button,input,select,textarea')].filter(e=>{const r=e.getBoundingClientRect();const t=e.type;return r.width>0&&t!=='hidden'&&t!=='checkbox'&&t!=='radio'&&(r.height<43||r.width<43)&&!(e.tagName==='A'&&e.closest('p,li,td,th,dd,.fil')&&r.height>=24)}).map(e=>e.tagName.toLowerCase()+'.'+String(e.className).split(' ')[0]+' '+Math.round(e.getBoundingClientRect().width)+'x'+Math.round(e.getBoundingClientRect().height));
parent.postMessage(JSON.stringify({w:d.clientWidth,sw:d.scrollWidth,sortent,petits}),'*')})</script>"""


def parcourir(client, file, motifs, anonyme=False):
    """Suit les liens internes depuis `file` ; ajoute à `motifs` une page par motif d'adresse (les pages d'accès sont étiquetées pour ne pas se confondre)."""
    vus = set()
    while file and len(vus) < LIMITE_PAGES:
        url = file.popleft()
        if url in vus or any(i in url for i in IGNORES):
            continue
        vus.add(url)
        reponse = client.get(url)
        if reponse.status_code in (301, 302, 303, 307, 308) and reponse["Location"].startswith("/"):
            file.append(reponse["Location"])
        elif reponse.status_code == 200 and "text/html" in reponse["Content-Type"]:
            html = reponse.content.decode()
            file.extend(lien for lien in LIEN.findall(html) if lien not in vus)
            motif = re.sub(r"\d+", "N", url.split("?")[0]) + ("?" if "?" in url else "")
            motifs.setdefault(("[accès] " if anonyme else "") + motif, (url, html))


def semer_et_parcourir():
    """Base de démonstration + une échéance de conformité (absente de la démonstration) ; renvoie {motif d'adresse: (adresse, html)}."""
    graine.semer(ecrire=lambda *_a, **_k: None, choisi=f"Essai-{secrets.token_hex(8)}-Xq9")
    call_command("charger_documents_juridiques", stdout=StringIO())      # la page des conditions générales n'a un texte long à mesurer qu'avec le brouillon chargé
    # Les formulaires d'inscription n'existent que si une CGU est publiée : on en publie une, propre, dans cette base éphémère (jamais ailleurs).
    DocumentJuridique.objects.create(type="cgu", version="mesure", langue="fr", titre="Conditions générales d'utilisation (mesure)",
                                     contenu="## Objet\n\nTexte de mesure.\n").publier()
    gerant = get_user_model().objects.filter(membre__role=Role.GERANT).order_by("pk").first()
    echeance = EcheanceConformite.objects.create(user=gerant, intitule="Échéance d'essai", date_echeance=date.today())
    FICHE_DOCUMENT.objects.create(user=gerant, name="Pièce d'essai", echeance_conformite=echeance,
                                  fichier=SimpleUploadedFile("piece.pdf", b"%PDF-1.4 essai", content_type="application/pdf"))
    motifs = {}
    # 1) l'application, connectée comme gérant ; 2) les pages d'accès, visiteur anonyme (identité « xi », feuilles et police propres)
    for connecte, departs in ((True, [reverse("index_annones"), *(reverse(nom) + parametres for nom, parametres in PAGES_SUPPLEMENTAIRES)]),
                              (False, [reverse("accounts_login")])):
        client = Client(raise_request_exception=False)
        if connecte:
            client.force_login(gerant)
        parcourir(client, deque(departs), motifs, anonyme=not connecte)
    return motifs


def vers_fichiers_locaux(html: str) -> str:
    """Remplace les adresses statiques par des fichiers locaux, pour ouvrir la page sans serveur."""
    def localiser(m):
        chemin = finders.find(urllib.parse.unquote(m.group(2)))
        return f'{m.group(1)}file://{chemin.replace("@", "%40")}"' if chemin else m.group(0)
    return re.sub(r'((?:href|src)=")' + re.escape(settings.STATIC_URL) + r'([^"]+)"', localiser, html)


def mesurer(page: Path, largeur: int, dossier: Path):
    cadre = dossier / f"cadre-{largeur}.html"
    cadre.write_text(f'<!doctype html><body><pre id="o"></pre><iframe src="file://{page}" style="width:{largeur}px;height:900px;border:0"></iframe>'
                     '<script>addEventListener("message",e=>{document.getElementById("o").textContent=e.data})</script>', encoding="utf-8")
    sortie = subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--virtual-time-budget=4000", "--dump-dom", f"file://{cadre}"],
                            capture_output=True, text=True, timeout=60, check=True).stdout
    trouve = re.search(r'<pre id="o">(.*?)</pre>', sortie, re.S)
    return json.loads(trouve.group(1).replace("&quot;", '"').replace("&amp;", "&")) if trouve and trouve.group(1) else None


def main(dossier: Path) -> int:
    if not Path(CHROME).exists():
        print(f"Navigateur introuvable ({CHROME}) : définir CHROME_BIN.", file=sys.stderr)
        return 2
    try:
        dossier.mkdir(parents=True, exist_ok=True)
    except OSError as erreur:
        print(f"Dossier de sortie inutilisable ({dossier}) : {erreur}", file=sys.stderr)
        return 2
    setup_test_environment()
    settings.ALLOWED_HOSTS = ["*"]
    connection.creation.create_test_db(verbosity=0)
    rapport = []
    try:
        motifs = semer_et_parcourir()
        for i, (motif, (url, html)) in enumerate(sorted(motifs.items())):
            page = dossier / f"page-{i}.html"
            page.write_text(vers_fichiers_locaux(html).replace("</body>", MESURE + "</body>"), encoding="utf-8")
            for largeur in LARGEURS:
                try:
                    mesure = mesurer(page, largeur, dossier)
                except (subprocess.SubprocessError, json.JSONDecodeError, OSError) as erreur:
                    print(f"Mesure impossible ({motif}, {largeur}px) : {erreur}", file=sys.stderr)
                    return 2
                rapport.append({"motif": motif, "url": url, "largeur": largeur, "mesure": mesure})
    finally:
        connection.creation.destroy_test_db(":memory:", verbosity=0)
    (dossier / "rapport.json").write_text(json.dumps(rapport, ensure_ascii=False, indent=1), encoding="utf-8")
    sans_mesure = [r for r in rapport if r["mesure"] is None]
    print(f"{len(rapport) // len(LARGEURS)} motifs de page ; {len(sans_mesure)} mesure(s) vide(s)")
    defauts = 0
    for largeur in LARGEURS:
        lot = [r for r in rapport if r["largeur"] == largeur and r["mesure"]]
        debordent = [r for r in lot if r["mesure"]["sw"] > r["mesure"]["w"] + 1]
        petites = sum(len(r["mesure"]["petits"]) for r in lot)
        print(f"{largeur:>4} px : {len(lot)} pages, {len(debordent)} défilent horizontalement, {petites} cible(s) de moins de 44 px")
        for r in debordent:
            print(f"        {r['url']} (largeur {r['mesure']['w']}, contenu {r['mesure']['sw']}) {r['mesure']['sortent'][:2]}")
        defauts += len(debordent) + petites
    return 1 if defauts or sans_mesure else 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    sys.exit(main(Path(sys.argv[1])))
