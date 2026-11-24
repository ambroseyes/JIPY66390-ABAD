"""Outils communs : ajouter sans jamais remplacer."""
import datetime

from django.utils import timezone


def obtenir(modele, cles, **valeurs_par_defaut):
    """Renvoie l'objet s'il existe déjà (sans le modifier), sinon le crée. Jamais de mise à jour."""
    objet, _ = modele.objects.get_or_create(defaults=valeurs_par_defaut, **cles)
    return objet


def aujourdhui():
    return timezone.localdate()


def dans(jours):
    """Date relative à aujourd'hui : les alertes de l'accueil restent d'actualité à chaque nouveau jeu de données."""
    return aujourdhui() + datetime.timedelta(days=jours)
