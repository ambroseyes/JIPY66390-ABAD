from urllib.parse import urlencode

from django import template
from django.urls import reverse

from identites import type_compte as types
from identites.fournisseurs import registre

register = template.Library()


@register.inclusion_tag("identites/_boutons.html")
def boutons_federes(type_compte=""):
    """Un bouton « Continuer avec … » par fournisseur configuré ; rien si aucun n'est configuré.
    Avec un type de compte reconnu (page d'inscription), il est transmis au départ pour être appliqué au compte créé."""
    type_canonique = types.normaliser(type_compte)
    requete = f"?{urlencode({'type': type_canonique})}" if type_canonique else ""
    return {"boutons": [{"libelle": f.libelle, "url": reverse("identites_connexion", args=[f.code]) + requete} for f in registre.disponibles()]}
