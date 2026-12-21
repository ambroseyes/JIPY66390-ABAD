from django import template

from abonnements import consommation

register = template.Library()
register.filter("libelle_ressource", consommation.libelle_ressource)
register.filter("libelle_fonctionnalite", consommation.libelle_fonctionnalite)
