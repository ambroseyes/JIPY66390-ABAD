"""Balise `{% load xxl_icons %}{% xxl_icon "immeuble" size=24 %}` : icône du catalogue XXL-Lockimmo, identifiant validé contre le catalogue.

Identifiant inconnu : erreur explicite en DEBUG, en test ou si `XXL_ICONS_STRICT` ; sinon rien n'est rendu (une icône manquante ne casse pas une page)."""
import logging
import sys

from django import template
from django.conf import settings
from django.template.loader import render_to_string

from core.icones import CATALOGUE

register = template.Library()
journal = logging.getLogger(__name__)

VARIANTES = ("clair", "sombre", "mono")
TAILLE_DEFAUT, TAILLE_MIN, TAILLE_MAX = 24, 12, 96


def _strict() -> bool:
    return bool(settings.DEBUG or getattr(settings, "XXL_ICONS_STRICT", False) or sys.argv[1:2] == ["test"])


def _taille(valeur) -> int:
    try:
        taille = int(valeur)
    except (TypeError, ValueError):
        raise template.TemplateSyntaxError(f"xxl_icon : taille numérique attendue, reçu {valeur!r}") from None
    if not TAILLE_MIN <= taille <= TAILLE_MAX:
        raise template.TemplateSyntaxError(f"xxl_icon : taille hors de {TAILLE_MIN}–{TAILLE_MAX} px ({taille})")
    return taille


@register.simple_tag
def xxl_icon(icon, size=TAILLE_DEFAUT, variant="mono", label="", css_class=""):
    """`variant="mono"` (défaut) suit la couleur du texte et donc le thème ; `clair`/`sombre` sont des illustrations en couleur."""
    try:
        if icon not in CATALOGUE:
            raise template.TemplateSyntaxError(f"xxl_icon : identifiant inconnu {icon!r} (voir static/xxl-icons/catalogue)")
        if variant not in VARIANTES:
            raise template.TemplateSyntaxError(f"xxl_icon : variante inconnue {variant!r} (clair, sombre, mono)")
        taille = _taille(size)
    except template.TemplateSyntaxError:
        if _strict():
            raise
        journal.warning("icône XXL ignorée : %r / %r / %r", icon, variant, size)
        return ""
    return render_to_string("components/xxl_icon.html", {"icon": icon, "size": taille, "variant": variant, "label": label, "css_class": css_class})
