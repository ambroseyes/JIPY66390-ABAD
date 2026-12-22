"""Mesures d'UNE page dans un navigateur réel : code HTTP, erreurs JavaScript, titre, h1, débordement horizontal.

Aucune valeur n'est inventée : chaque champ du résultat vient d'une lecture du navigateur (document.title, scrollWidth, écoute de la console).
Les résultats sont des objets immuables ; la lecture de la page ne modifie jamais la page.
"""
from dataclasses import dataclass
from pathlib import Path

LARGEURS = (360, 390, 768, 1024, 1440)
HAUTEUR = 900
LARGEURS_CAPTURE = (390, 1440)
MARQUES_DE_GABARIT = ("<", ">", "{%", "%}", "{{", "}}")
MAX_ELEMENTS_DEBORDANTS = 5

JS_LECTURE_PAGE = """(maxDebordants) => {
  const large = window.innerWidth;
  const visible = (e) => e.getClientRects().length > 0 && getComputedStyle(e).visibility !== 'hidden';
  const debordants = [...document.body.querySelectorAll('*')]
    .map((e) => ({e, r: e.getBoundingClientRect()}))
    .filter(({e, r}) => visible(e) && r.width > 0 && r.right > large + 1)
    .slice(0, maxDebordants)
    .map(({e, r}) => e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') + (e.className && typeof e.className === 'string' ? '.' + e.className.trim().split(/\\s+/).join('.') : '') + ' (droite=' + Math.round(r.right) + ')');
  return {
    titre: document.title,
    h1_visibles: [...document.querySelectorAll('h1')].filter(visible).map((h) => h.textContent.trim()),
    scroll_width: document.documentElement.scrollWidth,
    inner_width: large,
    debordants,
  };
}"""


@dataclass(frozen=True)
class MesurePage:
    """Résultat d'une page à une largeur."""
    libelle: str
    url: str
    largeur: int
    statut: int
    titre: str
    h1_visibles: tuple
    scroll_width: int
    inner_width: int
    debordants: tuple
    erreurs_console: tuple
    reponses_en_erreur: tuple

    @property
    def titre_sans_balise(self):
        return bool(self.titre.strip()) and not any(marque in self.titre for marque in MARQUES_DE_GABARIT)

    @property
    def a_un_h1(self):
        return len(self.h1_visibles) >= 1

    @property
    def sans_debordement(self):
        return self.scroll_width <= self.inner_width

    @property
    def sans_erreur_console(self):
        return not self.erreurs_console

    @property
    def anomalies(self):
        """Liste lisible de ce qui ne va pas (vide si la page est conforme)."""
        trouvees = []
        if self.statut != 200:
            trouvees.append(f"HTTP {self.statut}")
        if not self.titre_sans_balise:
            trouvees.append(f"titre invalide : {self.titre!r}")
        if not self.a_un_h1:
            trouvees.append("aucun <h1> visible")
        if not self.sans_debordement:
            trouvees.append(f"débordement horizontal : scrollWidth {self.scroll_width} > innerWidth {self.inner_width} ; candidats : {list(self.debordants)}")
        trouvees.extend(f"console : {message}" for message in self.erreurs_console)
        trouvees.extend(f"réponse en erreur : {reponse}" for reponse in self.reponses_en_erreur)
        return tuple(trouvees)

    @property
    def conforme(self):
        return not self.anomalies


class Ecoute:
    """Écoute, branchée UNE fois par page, de la console, des exceptions JS et des réponses HTTP >= 400 ; `vider` avant chaque chargement."""

    def __init__(self, page):
        self.erreurs, self.reponses = [], []
        page.on("console", lambda m: self.erreurs.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: self.erreurs.append(f"exception JS : {e}"))
        page.on("response", lambda r: self.reponses.append(f"{r.status} {r.url}") if r.status >= 400 else None)

    def vider(self):
        self.erreurs.clear()
        self.reponses.clear()


def lire_document(page, ecoute, libelle, chemin, largeur, statut):
    """Mesure le document actuellement affiché dans `page` (sans navigation)."""
    lecture = page.evaluate(JS_LECTURE_PAGE, MAX_ELEMENTS_DEBORDANTS)
    return MesurePage(libelle=libelle, url=chemin, largeur=largeur, statut=statut, titre=lecture["titre"],
                      h1_visibles=tuple(lecture["h1_visibles"]), scroll_width=lecture["scroll_width"], inner_width=lecture["inner_width"],
                      debordants=tuple(lecture["debordants"]), erreurs_console=tuple(ecoute.erreurs), reponses_en_erreur=tuple(ecoute.reponses))


def mesurer(page, ecoute, base, chemin, libelle, largeur, dossier_captures=None):
    """Charge `chemin` à `largeur` px et renvoie la MesurePage ; capture pleine page si `dossier_captures` est fourni."""
    page.set_viewport_size({"width": largeur, "height": HAUTEUR})
    ecoute.vider()
    reponse = page.goto(base + chemin, wait_until="load")
    page.wait_for_timeout(300)
    if dossier_captures is not None:
        page.screenshot(path=str(Path(dossier_captures) / f"{nom_de_fichier(libelle)}_{largeur}.png"), full_page=True)
    return lire_document(page, ecoute, libelle, chemin, largeur, reponse.status if reponse else 0)


def nom_de_fichier(libelle):
    return "".join(c if c.isalnum() else "-" for c in libelle.lower()).strip("-")
