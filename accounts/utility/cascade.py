"""Ce qu'une suppression emporte en cascade, pour l'annoncer avant que la personne ne confirme (B4).

On réutilise le ramasseur de l'administration de Django : il suit les mêmes clés étrangères que la suppression réelle, donc
la liste ne peut pas s'écarter de ce qui sera effectivement supprimé.
"""
from django.contrib.admin.utils import NestedObjects
from django.db import DEFAULT_DB_ALIAS

LIBELLE_CASCADE = "Sera aussi supprimé"


def elements_supprimes_avec(objet):
    """Couples (nom pluriel du type, nombre) de tout ce qui disparaîtra avec `objet`, hors `objet` lui-même."""
    ramasseur = NestedObjects(using=DEFAULT_DB_ALIAS)
    ramasseur.collect([objet])
    comptes = {}
    for modele, instances in ramasseur.data.items():
        autres = [i for i in instances if not (modele is type(objet) and i.pk == objet.pk)]
        if autres:
            comptes[modele._meta.verbose_name_plural] = len(autres)
    return sorted(comptes.items())


def texte_cascade(objet):
    """Phrase à afficher dans la confirmation, ou chaîne vide quand rien d'autre ne sera supprimé."""
    return ", ".join(f"{nombre} {nom}" for nom, nombre in elements_supprimes_avec(objet))
