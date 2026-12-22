"""Limitation de débit des routes sensibles : un compteur par (route, adresse du client ou compte connecté) dans la fenêtre donnée.

Le compteur vit dans le cache Django ; la clé est hachée (aucune adresse ni identifiant en clair). Si le cache est indisponible la limite est
suspendue (échec ouvert, erreur journalisée) : bloquer tout le monde à cause d'une panne de cache serait pire que de perdre la limite.
"""
import hashlib
import logging
import time
from functools import wraps

from django.conf import settings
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


def _cle_compte(nom: str, identifiant: str) -> str:
    """Clé du plafond par compte : l'identifiant (normalisé : espaces et casse) n'apparaît que haché, jamais en clair."""
    normalise = (identifiant or "").strip().lower()
    return "identites-compte:" + hashlib.sha256(f"{nom}|{normalise}".encode()).hexdigest()


def _evenements_dans_la_fenetre(cle: str) -> list:
    debut = time.time() - settings.IDENTITES_FENETRE_COMPTE
    return [instant for instant in cache.get(cle, []) if instant > debut]


def compte_verrouille(nom: str, identifiant: str) -> bool:
    """Plafond par compte visé, indépendant de l'adresse du client. Fenêtre glissante : le verrou se lève dès que les plus anciens échecs sortent
    de la fenêtre. Un compte inconnu est traité comme un compte existant (pas d'énumération)."""
    try:
        return len(_evenements_dans_la_fenetre(_cle_compte(nom, identifiant))) >= settings.IDENTITES_LIMITE_COMPTE
    except Exception:
        logger.exception("cache indisponible : plafond par compte suspendu")
        return False


def noter_echec_compte(nom: str, identifiant: str) -> None:
    """Enregistre un événement pour ce compte. À ne pas appeler pour une tentative déjà refusée : un blocage ne se prolonge pas par insistance."""
    cle = _cle_compte(nom, identifiant)
    try:
        recents = _evenements_dans_la_fenetre(cle) + [time.time()]
        cache.set(cle, recents[-settings.IDENTITES_LIMITE_COMPTE:], settings.IDENTITES_FENETRE_COMPTE)
    except Exception:
        logger.exception("cache indisponible : échec non comptabilisé pour le plafond par compte")


def oublier_compte(nom: str, identifiant: str) -> None:
    try:
        cache.delete(_cle_compte(nom, identifiant))
    except Exception:
        logger.exception("cache indisponible : plafond par compte non remis à zéro")


def _refuse_par_compte(nom: str, request, champ_compte: str) -> bool:
    """Plafond par adresse e-mail visée par le formulaire (envoi de courriel) : compte chaque envoi accepté, refuse au-delà du plafond."""
    cible = request.POST.get(champ_compte, "") if request.method == "POST" else ""
    if not cible.strip():
        return False
    if compte_verrouille(nom, cible):
        return True
    noter_echec_compte(nom, cible)
    return False


def limiter(nom: str, maximum: int, fenetre: int = FENETRE_SECONDES, champ_compte: str = ""):
    """`champ_compte` : nom du champ POST portant l'adresse visée ; ajoute le plafond par compte (SEC-07) au plafond par client."""
    def decorateur(vue):
        @wraps(vue)
        def enveloppe(request, *args, **kwargs):
            refuse = depasse(nom, request, maximum, fenetre) or (champ_compte and _refuse_par_compte(nom, request, champ_compte))
            if refuse:
                return render(request, "identites/limite.html", {"message": MESSAGE}, status=429)
            return vue(request, *args, **kwargs)
        return enveloppe
    return decorateur
