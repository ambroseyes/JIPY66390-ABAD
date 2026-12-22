"""Parcours navigateur : pages publiques, clavier de la connexion, inscription réelle, connexion, pages connectées, déconnexion.

Le serveur et la base sont fournis par `lancer.py` ; ce module ne connaît que l'adresse du serveur, un e-mail et un mot de passe
générés à l'exécution. Rien ici n'écrit de secret ni ne parle à un autre serveur que `base`.
"""
from mesures import LARGEURS, LARGEURS_CAPTURE, Ecoute, lire_document, mesurer

PAGES_PUBLIQUES = (
    ("accueil (connexion)", "/"),
    ("choix du type de compte", "/creation-comptes/"),
    ("inscription particulier", "/creer-comptes/particulier"),
    ("conditions générales", "/conditions-generales/"),
)
PAGES_CONNECTEES = (
    ("tableau de bord", "/XXL-IMMO/accueil"),
    ("mon compte", "/XXL-IMMO/mon-compte/"),
    ("organisation", "/compte/organisation/"),
    ("md_locative biens", "/XXL-IMMO/md_locative/biens/"),
    ("md_locative locataires", "/XXL-IMMO/md_locative/locataires/"),
    ("md_finance prêts", "/XXL-IMMO/md_finance/prets/"),
    ("md_conformite échéances", "/XXL-IMMO/md_conformite/echeances/"),
    ("md_travaux", "/XXL-IMMO/md_travaux/"),
    ("md_GED", "/XXL-IMMO/md_GED/"),
    ("md_cptable grand livre", "/XXL-IMMO/md_cptable/grand-livre/"),
)
TOUCHES_MAX = 15
JS_ELEMENT_ACTIF = """() => {
  const e = document.activeElement; if (!e || e === document.body) return null;
  const s = getComputedStyle(e);
  const contour = s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) > 0;
  return {balise: e.tagName.toLowerCase(), nom: e.getAttribute('name') || '', type: e.getAttribute('type') || '',
          texte: (e.innerText || e.getAttribute('aria-label') || e.getAttribute('href') || '').trim().slice(0, 40),
          focus_visible: e.matches(':focus-visible'), contour, ombre: s.boxShadow !== 'none'};
}"""


def mesurer_pages(page, ecoute, base, pages, dossier_captures):
    """Mesure chaque page aux cinq largeurs ; captures aux largeurs de LARGEURS_CAPTURE."""
    mesures = []
    for libelle, chemin in pages:
        for largeur in LARGEURS:
            capture = dossier_captures if largeur in LARGEURS_CAPTURE else None
            mesures.append(mesurer(page, ecoute, base, chemin, libelle, largeur, capture))
    return mesures


def parcourir_clavier(page, base):
    """Appuie sur Tab depuis le haut de la page de connexion ; renvoie la suite des éléments focalisés (sans invention)."""
    page.set_viewport_size({"width": 1280, "height": 900})
    page.goto(base + "/", wait_until="load")
    suite = []
    for _ in range(TOUCHES_MAX):
        page.keyboard.press("Tab")
        actif = page.evaluate(JS_ELEMENT_ACTIF)
        if actif is None or (suite and actif == suite[0]):
            break
        suite.append(actif)
    return suite


def ordre_clavier_attendu(suite):
    """Vrai si le champ e-mail, le champ mot de passe puis le bouton d'envoi reçoivent le focus dans cet ordre."""
    def rang(predicat):
        return next((i for i, e in enumerate(suite) if predicat(e)), None)
    courriel = rang(lambda e: e["nom"] == "email")
    mot_de_passe = rang(lambda e: e["nom"] == "password")
    envoi = rang(lambda e: e["balise"] == "button" and e["type"] == "submit")
    rangs = (courriel, mot_de_passe, envoi)
    return None not in rangs and list(rangs) == sorted(rangs)


def remplir_inscription(page, email, mot_de_passe):
    champs = {"nom": "Dupont", "prenom": "Jean", "email": email, "password": mot_de_passe, "password2": mot_de_passe,
              "adresse": "1 rue de l'Exemple", "code_postal": "75000", "numero_tel1": "+33612345678", "numero_tel2": "+33698765432"}
    for nom, valeur in champs.items():
        page.fill(f"form [name={nom}]", valeur)
    for case in ("actived", "accepte_cgu"):
        if page.locator(f"form [name={case}]").count():
            page.check(f"form [name={case}]")


def s_inscrire(page, base, email, mot_de_passe, dossier_captures):
    """Formulaire réel d'inscription (particulier) avec acceptation des CGU ; renvoie l'URL atteinte et le titre."""
    page.set_viewport_size({"width": 1280, "height": 900})
    page.goto(base + "/creer-comptes/particulier", wait_until="load")
    remplir_inscription(page, email, mot_de_passe)
    page.screenshot(path=str(dossier_captures / "inscription-remplie_1280.png"), full_page=True)
    with page.expect_navigation(wait_until="load"):
        page.click("form:has([name=accepte_cgu]) button[type=submit]")
    return page.url, page.title()


def est_connecte(context):
    return any(cookie["name"] == "sessionid" for cookie in context.cookies())


def se_deconnecter(page, base):
    """Clique sur « Se déconnecter » depuis la page Mon compte (formulaire POST) ; renvoie l'URL atteinte."""
    page.goto(base + "/XXL-IMMO/mon-compte/", wait_until="load")
    with page.expect_navigation(wait_until="load"):
        page.click("form[action$='/logout/'] button[type=submit]")
    return page.url


def se_connecter(page, base, email, mot_de_passe, dossier_captures):
    page.set_viewport_size({"width": 1280, "height": 900})
    page.goto(base + "/", wait_until="load")
    page.fill("form [name=email]", email)
    page.fill("form [name=password]", mot_de_passe)
    page.screenshot(path=str(dossier_captures / "connexion-remplie_1280.png"), full_page=True)
    with page.expect_navigation(wait_until="load"):
        page.click("form:has([name=password]) button[type=submit]")
    return page.url


DOCUMENT_DEFECTUEUX = ("<!doctype html><html><head><title>{% block titre %}<b>x</b></title></head><body>"
                       "<div style='width:2000px;height:20px;background:#c00'>trop large</div>"
                       "<script>console.error('erreur volontaire')</script></body></html>")


def controle_negatif(navigateur):
    """Prouve que les contrôles détectent un défaut : une page volontairement fausse (titre à balise, sans h1, 2000 px, erreur console)."""
    page = navigateur.new_page(viewport={"width": 360, "height": 900})
    ecoute = Ecoute(page)
    page.set_content(DOCUMENT_DEFECTUEUX)
    mesure = lire_document(page, ecoute, "page volontairement défectueuse", "(set_content)", 360, 200)
    page.close()
    return mesure


def jouer(navigateur, base, email, mot_de_passe, dossier_captures):
    """Joue tout le parcours ; renvoie un dictionnaire de résultats (mesures, clavier, étapes)."""
    etapes = []
    anonyme = navigateur.new_context(locale="fr-FR")
    page = anonyme.new_page()
    ecoute = Ecoute(page)
    publiques = mesurer_pages(page, ecoute, base, PAGES_PUBLIQUES, dossier_captures)
    clavier = parcourir_clavier(page, base)
    url, titre = s_inscrire(page, base, email, mot_de_passe, dossier_captures)
    etapes.append(("inscription", f"URL après envoi : {url} ; titre : {titre!r} ; session ouverte : {est_connecte(anonyme)}"))
    if est_connecte(anonyme):
        etapes.append(("déconnexion avant connexion", f"URL : {se_deconnecter(page, base)} ; session ouverte : {est_connecte(anonyme)}"))
    etapes.append(("connexion", f"URL après envoi : {se_connecter(page, base, email, mot_de_passe, dossier_captures)} ; session ouverte : {est_connecte(anonyme)}"))
    connectees = mesurer_pages(page, ecoute, base, PAGES_CONNECTEES, dossier_captures)
    etapes.append(("déconnexion", f"URL : {se_deconnecter(page, base)} ; session ouverte : {est_connecte(anonyme)}"))
    apres = page.goto(base + "/XXL-IMMO/accueil", wait_until="load")
    etapes.append(("accès à une page protégée après déconnexion", f"HTTP {apres.status} ; URL finale {page.url} (redirigé vers la connexion avec ?next=)" if "next=" in page.url else f"HTTP {apres.status} ; URL finale {page.url} (PAS de redirection vers la connexion)"))
    anonyme.close()
    return {"controle": controle_negatif(navigateur), "publiques": publiques, "connectees": connectees, "clavier": clavier, "etapes": etapes}
