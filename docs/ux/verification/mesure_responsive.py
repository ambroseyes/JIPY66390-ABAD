"""Mesure de responsivité par viewport avec Playwright (Chromium) : pas d'iframe, la fenêtre a la largeur exacte.

Usage (depuis la racine du dépôt) :
    PYTHONPATH=. python docs/ux/verification/mesure_responsive.py <dossier_de_sortie> [largeurs...]
Réutilise le parcours de mesure_mobile.py (base de démonstration fictive, en mémoire). Pour chaque motif de page et chaque largeur
(par défaut 320, 390, 430, 768, 1024, 1280, 1920, et 1280 avec zoom 200 %, simulé par une fenêtre de 640 px) :
  - `debord`  : le document défile horizontalement (scrollWidth > clientWidth) ;
  - `sortent` : éléments dépassant du cadre hors d'un conteneur à défilement propre ;
  - `petits`  : liens/boutons/champs de moins de 44 px (cibles tactiles, largeurs <= 768 px seulement) ;
  - `tronques`: éléments dont le texte est coupé (text-overflow: ellipsis effectif) sans attribut title.
Code de sortie : 0 si aucun défaut de débordement, 1 sinon, 2 en cas d'erreur d'environnement. Les captures ne sont PAS écrites.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mesure_mobile as mm  # noqa: E402  (initialise Django)
from django.db import connection  # noqa: E402
from django.conf import settings  # noqa: E402
from django.test.utils import setup_test_environment  # noqa: E402

LARGEURS = (320, 390, 430, 768, 1024, 1280, 1920, 640)   # 640 px = 1280 px à 200 % de zoom
JS = """() => {
  const d = document.documentElement;
  const dans = e => { for (let p = e.parentElement; p; p = p.parentElement) { const o = getComputedStyle(p).overflowX; if (o === 'auto' || o === 'scroll' || o === 'hidden') return true } return false };
  const nom = e => e.tagName.toLowerCase() + (e.className && typeof e.className === 'string' ? '.' + e.className.split(' ')[0] : '');
  const sortent = [...document.querySelectorAll('body *')].filter(e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.right > d.clientWidth + 1 && !dans(e) }).slice(0, 4).map(e => nom(e) + '@' + Math.round(e.getBoundingClientRect().right));
  const petits = [...document.querySelectorAll('a,button,input,select,textarea')].filter(e => { const r = e.getBoundingClientRect(); const t = e.type; const cs = getComputedStyle(e);
    return r.width > 0 && cs.visibility !== 'hidden' && t !== 'hidden' && t !== 'checkbox' && t !== 'radio' && (r.height < 43 || r.width < 43) && !(e.tagName === 'A' && e.closest('p,li,td,th,dd,.fil,.message,.aide-champ') && r.height >= 24) && !e.classList.contains('lien-evitement') })
    .slice(0, 6).map(e => nom(e) + ' ' + Math.round(e.getBoundingClientRect().width) + 'x' + Math.round(e.getBoundingClientRect().height));
  const tronques = [...document.querySelectorAll('body *')].filter(e => { const cs = getComputedStyle(e); return cs.textOverflow === 'ellipsis' && e.scrollWidth > e.clientWidth + 1 && !e.title && !e.getAttribute('aria-label') }).slice(0, 4).map(nom);
  const menu = document.querySelector('[data-bascule-menu],.bouton-menu,#bouton-menu,button[aria-controls]');
  return { w: d.clientWidth, sw: d.scrollWidth, sortent, petits, tronques, menu: menu ? (menu.getAttribute('aria-expanded') || 'sans-aria-expanded') : null };
}"""


def main(dossier: Path, largeurs) -> int:
    from playwright.sync_api import sync_playwright
    dossier.mkdir(parents=True, exist_ok=True)
    setup_test_environment()
    settings.ALLOWED_HOSTS = ["*"]
    connection.creation.create_test_db(verbosity=0)
    rapport = []
    try:
        motifs = mm.semer_et_parcourir()
        with sync_playwright() as p:
            navigateur = p.chromium.launch(executable_path=mm.CHROME)
            for i, (motif, (url, html)) in enumerate(sorted(motifs.items())):
                page_fichier = dossier / f"page-{i}.html"
                page_fichier.write_text(mm.vers_fichiers_locaux(html), encoding="utf-8")
                for largeur in largeurs:
                    ctx = navigateur.new_context(viewport={"width": largeur, "height": 900})
                    pg = ctx.new_page()
                    pg.goto(f"file://{page_fichier}", wait_until="load")
                    m = pg.evaluate(JS)
                    ctx.close()
                    rapport.append({"motif": motif, "url": url, "largeur": largeur, "mesure": m})
            navigateur.close()
    finally:
        connection.creation.destroy_test_db(":memory:", verbosity=0)
    (dossier / "rapport.json").write_text(json.dumps(rapport, ensure_ascii=False, indent=1), encoding="utf-8")
    total = 0
    for largeur in largeurs:
        lot = [r for r in rapport if r["largeur"] == largeur]
        deb = [r for r in lot if r["mesure"]["sw"] > r["mesure"]["w"] + 1]
        pet = sum(len(r["mesure"]["petits"]) for r in lot) if largeur <= 768 else 0
        tro = sum(len(r["mesure"]["tronques"]) for r in lot)
        print(f"{largeur:>5} px : {len(lot)} pages, {len(deb)} défilent horizontalement, {pet} cible(s) < 44 px, {tro} texte(s) tronqué(s)")
        for r in deb:
            print(f"        {r['url']} (w {r['mesure']['w']}, sw {r['mesure']['sw']}) {r['mesure']['sortent'][:2]}")
        total += len(deb)
    return 1 if total else 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    sys.exit(main(Path(sys.argv[1]), tuple(int(a) for a in sys.argv[2:]) or LARGEURS))
