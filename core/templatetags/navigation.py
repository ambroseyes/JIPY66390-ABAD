"""Balise `{% menu_principal %}` : l'en-tête et la navigation par activités, repérés selon la clé `nav_actif` de l'écran."""
from django import template

from core.navigation import construire_navigation

register = template.Library()


@register.inclusion_tag("core/_menu_principal.html", takes_context=True)
def menu_principal(context):
    requete = context.get("request")
    user = getattr(requete, "user", None) or context.get("user")
    if user is None or not getattr(user, "is_authenticated", False):
        return {"navigation": None}
    return {"navigation": construire_navigation(user, context.get("nav_actif"))}
