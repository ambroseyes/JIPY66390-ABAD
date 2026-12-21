from django import template
from django.urls import reverse

from identites.fournisseurs import registre

register = template.Library()


@register.inclusion_tag("identites/_boutons.html")
def boutons_federes():
    """Un bouton « Continuer avec … » par fournisseur configuré ; rien si aucun n'est configuré."""
    return {"boutons": [{"libelle": f.libelle, "url": reverse("identites_connexion", args=[f.code])} for f in registre.disponibles()]}
