"""Sessions d'un utilisateur (IAM-6) : enregistrer à la connexion, oublier à la déconnexion, lister, fermer une, les autres, ou toutes.

Fermer = supprimer la session du magasin configuré (base ou cache) : l'appareil est déconnecté à sa prochaine requête, sans attendre l'expiration.
La liste oublie les sessions qui n'existent plus dans le magasin (expirées, supprimées ailleurs).
"""
from importlib import import_module

from django.conf import settings

from core.models import SessionUtilisateur


def _magasin(cle=None):
    return import_module(settings.SESSION_ENGINE).SessionStore(session_key=cle)


def enregistrer(user, cle):
    """Note la session (idempotent). Une clé absente n'est pas notée : il n'y a rien à fermer plus tard."""
    if cle:
        SessionUtilisateur.objects.get_or_create(session_key=cle, defaults={"user": user})


def oublier(cle):
    if cle:
        SessionUtilisateur.objects.filter(session_key=cle).delete()


def lister(user):
    """Les sessions vivantes de `user`, la plus récente d'abord ; celles qui n'existent plus dans le magasin sont oubliées au passage."""
    vivantes = []
    for session in SessionUtilisateur.objects.filter(user=user):
        if _magasin().exists(session.session_key):
            vivantes.append(session)
        else:
            session.delete()
    return vivantes


def fermer(session):
    _magasin(session.session_key).delete()
    session.delete()


def fermer_toutes(user, sauf_cle=None):
    """Ferme toutes les sessions de `user` (sauf éventuellement `sauf_cle`) ; renvoie leur nombre."""
    fermees = 0
    for session in SessionUtilisateur.objects.filter(user=user).exclude(session_key=sauf_cle or ""):
        fermer(session)
        fermees += 1
    if fermees:
        from securite.journal import Action, consigner    # SEC-19 : révocation journalisée (nombre seulement, jamais les clés de session)
        consigner(Action.SESSIONS_REVOQUEES, objet_type="auth.user", objet_id=user.pk, details={"nombre": fermees})
    return fermees
