"""Aide commune aux tests de la coque : le lien de menu repéré « page courante » porte désormais un pictogramme puis le libellé dans un `<span>`."""
import re


def motif_lien_courant(libelle: str) -> str:
    """Motif d'un lien de menu (groupe, écran imbriqué ou utilitaire) marqué `aria-current="page"` et portant ce libellé."""
    return (r'aria-current="page"[^>]*>(?:<svg\b[^>]*>.*?</svg>\s*)?<span class="lien-menu__texte">' + re.escape(libelle) + r"</span></a>")


def lien_courant(html: str, libelle: str):
    """Le lien de menu courant de ce libellé dans `html`, ou None."""
    return re.search(motif_lien_courant(libelle), html, re.S)
