"""Lecture de la période (`debut`, `fin`) d'un écran de consultation : par défaut l'année civile en cours, un message lisible si elle est erronée."""
from datetime import date

from django.utils import timezone


def lire_periode(parametres):
    """Renvoie (debut, fin, erreur). `erreur` est un texte lisible ou `None` ; en cas d'erreur, la période par défaut est renvoyée."""
    annee = timezone.localdate().year
    defaut = (date(annee, 1, 1), date(annee, 12, 31))
    try:
        debut = date.fromisoformat(parametres.get("debut") or defaut[0].isoformat())
        fin = date.fromisoformat(parametres.get("fin") or defaut[1].isoformat())
    except ValueError:
        return (*defaut, "La période est invalide : saisissez des dates au format AAAA-MM-JJ.")
    if debut > fin:
        return (*defaut, "La période est inversée : le début suit la fin.")
    return debut, fin, None
