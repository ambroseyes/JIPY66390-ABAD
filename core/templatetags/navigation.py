"""Balises de la coque : `{% menu_principal %}` (barre latérale par activités, repérée selon la clé `nav_actif` de l'écran) et `{% barre_haute %}`
(recherche globale et accès au profil, à droite de la barre supérieure ; le fil d'Ariane et le bouton de menu sont dans `base_app.html`)."""
from django import template

from core import services
from core.icones import svg
from core.navigation import construire_navigation

register = template.Library()


def _utilisateur(context):
    requete = context.get("request")
    user = getattr(requete, "user", None) or context.get("user")
    return user if user is not None and getattr(user, "is_authenticated", False) else None


@register.simple_tag
def icone(nom, classe=""):
    return svg(nom, classe)


@register.inclusion_tag("core/_menu_principal.html", takes_context=True)
def menu_principal(context):
    user = _utilisateur(context)
    return {"navigation": construire_navigation(user, context.get("nav_actif")) if user else None}


@register.inclusion_tag("core/_barre_haute.html", takes_context=True)
def barre_haute(context):
    user = _utilisateur(context)
    if user is None:
        return {"utilisateur": None}
    nom = user.get_full_name().strip()
    initiales = "".join(partie[0] for partie in nom.split()[:2]) if nom else user.get_username()[:1]
    return {"utilisateur": user, "plusieurs_agences": len(services.adhesions_de(user)) > 1, "nom_affiche": nom or user.get_username(), "initiales": initiales.upper()}
