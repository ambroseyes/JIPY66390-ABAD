from django import template

register = template.Library()

COLONNES_DE_LIBELLE = ("designation", "name")


@register.filter
def libelle_du_referentiel(element, colonne):
    """Libellé d'un référentiel d'agence : la colonne `designation` ou `name`, jamais un autre attribut ; chaîne vide sinon."""
    return getattr(element, colonne, "") if colonne in COLONNES_DE_LIBELLE else ""
