"""Pictogrammes de la coque : tracés SVG vectoriels (trait de 1,7, bouts arrondis), fournis par le code, jamais par l'utilisateur.

Ils sont décoratifs (`aria-hidden`) : le libellé texte porte le sens. Le pictogramme de marque est PROVISOIRE, en attendant le logo officiel de la direction
(variantes claire, sombre et compacte à fournir en SVG)."""
from django.utils.html import format_html
from django.utils.safestring import mark_safe

ICONES = {
    "marque": '<path d="M3 11 12 4l9 7v9h-6v-6H9v6H3z"/><path d="M12 4v5"/>',
    "accueil": '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/>'
               '<rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
    "location": '<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M9 7h1m4 0h1M9 11h1m4 0h1M9 15h1m4 0h1M10 21v-3h4v3"/>',
    "travaux": '<path d="M14 6 17 3a6 6 0 0 1-7 8L4 17a2 2 0 0 0 3 3l6-6a6 6 0 0 0 8-7l-3 3z"/>',
    "finance": '<rect x="3" y="6" width="18" height="14" rx="2"/><path d="M3 7 17 3v3m4 5h-6v4h6"/>',
    "conformite": '<path d="M12 3 4 6v6c0 4 3 7 8 9 5-2 8-5 8-9V6z"/><path d="m8 12 3 3 5-6"/>',
    "analyse": '<path d="M4 20V10m6 10V4m6 16v-7m4 7H2"/>',
    "compte": '<circle cx="12" cy="8" r="4"/><path d="M4 21v-1a7 7 0 0 1 16 0v1"/>',
    "equipe": '<circle cx="9" cy="8" r="3"/><path d="M3 20v-2a6 6 0 0 1 12 0v2M16 5a3 3 0 0 1 0 6m1 3a5 5 0 0 1 4 5v1"/>',
    "aide": '<circle cx="12" cy="12" r="9"/><path d="M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .9-1 1.6M12 17h.01"/>',
    "menu": '<path d="M4 7h16M4 12h16M4 17h16"/>',
    "fermer": '<path d="M6 6l12 12M18 6 6 18"/>',
    "reduire": '<path d="m11 7-5 5 5 5m7-10-5 5 5 5"/>',
    "recherche": '<circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 4 4"/>',
}


def svg(nom: str, classe: str = "") -> str:
    """Le `<svg>` décoratif du pictogramme `nom` (KeyError si inconnu : un nom faux se voit dès les tests, pas en production)."""
    return format_html('<svg class="icone{}" viewBox="0 0 24 24" aria-hidden="true" focusable="false">{}</svg>',
                       f" {classe}" if classe else "", mark_safe(ICONES[nom]))  # noqa: S308 - tracés constants ci-dessus
