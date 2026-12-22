"""Limitation de débit des routes sensibles : un compteur par (route, adresse du client ou compte connecté) dans la fenêtre donnée.

Le compteur vit dans le cache Django ; la clé est hachée (aucune adresse ni identifiant en clair). Si le cache est indisponible la limite est
suspendue (échec ouvert, erreur journalisée) : bloquer tout le monde à cause d'une panne de cache serait pire que de perdre la limite.
"""
import hashlib
import logging
from functools import wraps

from django.core.cache import cache
from django.shortcuts import render

from audit.services import adresse_du_client

logger = logging.getLogger("identites.limitation")

FENETRE_SECONDES = 5 * 60
LIMITE_ENTREE = 20      # démarrage d'une connexion par fournisseur, confirmation d'inscription, liaison, vérification
LIMITE_RETOUR = 30      # retour du fournisseur (un aller-retour Apple compte pour deux : POST puis GET)
LIMITE_PORTAIL = 60     # portail externe (page + téléchargements) : route publique, jeton de 256 bits, plafond large pour un usage normal
LIMITE_TRANSFERT = 5    # transfert de propriété (le mot de passe y est rejoué : c'est une cible de force brute)

MESSAGE = "Trop de tentatives. Réessayez dans quelques minutes."


def _cle(nom: str, request) -> str:
    user = getattr(request, "user", None)
    sujet = f"u{user.pk}" if user is not None and user.is_authenticated else f"a{adresse_du_client(request) or ''}"
    return "identites-limite:" + hashlib.sha256(f"{nom}|{sujet}".encode()).hexdigest()


def depasse(nom: str, request, maximum: int, fenetre: int = FENETRE_SECONDES) -> bool:
    """Compte cet appel ; vrai quand le plafond de la fenêtre est dépassé."""
    cle = _cle(nom, request)
    try:
        cache.add(cle, 0, fenetre)
        try:
            return cache.incr(cle) > maximum
        except ValueError:                      # expiré entre add et incr
            cache.set(cle, 1, fenetre)
            return False
    except Exception:
        logger.exception("cache indisponible : limitation de débit suspendue")
        return False


def limiter(nom: str, maximum: int, fenetre: int = FENETRE_SECONDES):
    def decorateur(vue):
        @wraps(vue)
        def enveloppe(request, *args, **kwargs):
            if depasse(nom, request, maximum, fenetre):
                return render(request, "identites/limite.html", {"message": MESSAGE}, status=429)
            return vue(request, *args, **kwargs)
        return enveloppe
    return decorateur
