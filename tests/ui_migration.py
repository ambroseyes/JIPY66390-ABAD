"""Contrôles partagés de la migration visuelle (phase B) : un gabarit migré n'utilise plus Bootstrap ni de style en ligne."""
import re
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent

# Jetons de classe propres à Bootstrap (grille, boutons, formulaires, tableaux, alertes, utilitaires).
CLASSE_BOOTSTRAP = re.compile(
    r"^(container(-fluid)?|row|col(-[a-z]{2})?(-\d{1,2})?|btn(-[a-z-]+)?|card(-[a-z-]+)?|form-(control|group|text|select|label|check(-[a-z]+)?)"
    r"|table(-[a-z-]+)?|alert(-[a-z]+)?|invalid-feedback|has-error|is-invalid|d-(flex|none|block|inline)|justify-content-[a-z]+"
    r"|text-(center|start|end|muted|danger|success|primary|white)|bg-[a-z]+|(m|p)[trblxy]?-\d|wrapper-login-btn|my_required|nav-link|nav-pills|tab-pane)$"
)
ATTRIBUT_CLASSE = re.compile(r'class="([^"]*)"')
STYLE_EN_LIGNE = re.compile(r'\sstyle\s*=')
BALISE_DJANGO = re.compile(r"\{[{%].*?[}%]\}", re.S)


def classes_bootstrap(texte: str) -> set[str]:
    """Classes Bootstrap trouvées dans les attributs `class` d'un gabarit (les balises Django sont ignorées)."""
    trouvees = set()
    for valeur in ATTRIBUT_CLASSE.findall(BALISE_DJANGO.sub(" ", texte)):
        trouvees |= {jeton for jeton in valeur.split() if CLASSE_BOOTSTRAP.match(jeton)}
    return trouvees


def gabarits_du_module(dossier_module: str) -> list[Path]:
    return sorted((RACINE / dossier_module / "templates").rglob("*.html"))
