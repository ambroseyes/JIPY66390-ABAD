"""Pictogrammes de la coque : tracés SVG vectoriels (trait de 1,7, bouts arrondis), fournis par le code, jamais par l'utilisateur.

Les tracés viennent du catalogue XXL-Lockimmo (grille 24, trait arrondi) ; les anciens identifiants restent en alias. Ils sont décoratifs (`aria-hidden`) : le libellé texte porte le sens. Le pictogramme de marque est PROVISOIRE, en attendant le logo officiel de la direction
(variantes claire, sombre et compacte à fournir en SVG)."""
import re
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from django.utils.html import format_html
from django.utils.safestring import mark_safe

# Le pictogramme de marque reste distinct du catalogue (logo, pas une icône d'interface).
_MARQUE = '<path d="M3 11 12 4l9 7v9h-6v-6H9v6H3z"/><path d="M12 4v5"/>'
# Anciens identifiants de la coque -> identifiant du catalogue XXL-Lockimmo (static/xxl-icons/).
ALIAS = {"accueil": "tableau", "location": "cles", "finance": "banque", "recherche": "rechercher", "compte": "utilisateur",
         "lieux": "carte"}  # lieux : « Localisation » du catalogue couvre déjà le besoin
_DOSSIER_MONO = Path(__file__).resolve().parent.parent / "static" / "xxl-icons" / "mono"
_TRACE = re.compile(r'<path fill="none"[^>]*\sd="([^"]+)"')


def _charger_catalogue() -> dict:
    """Source unique : les SVG `mono` du catalogue (générés par design/xxl-icons/build.cjs). Un dossier absent ou vide est une erreur franche."""
    catalogue = {}
    for fichier in sorted(_DOSSIER_MONO.glob("*.svg")):
        trace = _TRACE.search(fichier.read_text(encoding="utf-8"))
        if trace is None:
            raise ImproperlyConfigured(f"Icône du catalogue illisible : {fichier}")
        catalogue[fichier.stem] = format_html('<path d="{}"/>', trace.group(1))
    if not catalogue:
        raise ImproperlyConfigured(f"Catalogue d'icônes introuvable : {_DOSSIER_MONO}")
    return catalogue


CATALOGUE = _charger_catalogue()
ICONES = {**CATALOGUE, **{ancien: CATALOGUE[nouveau] for ancien, nouveau in ALIAS.items()}, "marque": mark_safe(_MARQUE)}  # noqa: S308 - constant


def svg(nom: str, classe: str = "") -> str:
    """Le `<svg>` décoratif du pictogramme `nom` (KeyError si inconnu : un nom faux se voit dès les tests, pas en production)."""
    return format_html('<svg class="icone{}" viewBox="0 0 24 24" aria-hidden="true" focusable="false">{}</svg>',
                       f" {classe}" if classe else "", mark_safe(ICONES[nom]))
