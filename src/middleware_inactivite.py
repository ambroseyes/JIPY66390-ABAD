"""SEC-10 : fin de session après une période d'inactivité et au bout d'une durée absolue (0 = désactivé pour chacune).

Réglages : SESSION_INACTIVITE_SECONDES (30 min par défaut), SESSION_INACTIVITE_ADMIN_SECONDES (15 min, comptes d'administration :
is_staff ou is_superuser), SESSION_DUREE_ABSOLUE_SECONDES (12 h : l'activité ne la prolonge jamais).

Les horodatages vivent dans la session : le début à l'ouverture de session (signal), la dernière activité réécrite au plus une fois par minute.
Une session sans horodatage (ouverte avant l'activation) est horodatée, pas fermée.
"""
import time

from django.conf import settings
from django.contrib.auth import logout
from django.contrib.auth.signals import user_logged_in
from django.dispatch import receiver

CLE_ACTIVITE = "_derniere_activite"
CLE_DEBUT = "_debut_session"
PAS_ECRITURE_SECONDES = 60


@receiver(user_logged_in, dispatch_uid="session_debut_absolu")
def _noter_le_debut(sender, request, user, **_kwargs):
    if request is not None:
        request.session[CLE_DEBUT] = time.time()
        request.session[CLE_ACTIVITE] = time.time()


def derniere_activite(session):
    """Contrat public : horodatage (`time.time()`) de la dernière activité de la session, ou None. Réécrit au plus toutes les PAS_ECRITURE_SECONDES."""
    return session.get(CLE_ACTIVITE)


def delai_inactivite(user) -> int:
    """Délai applicable à ce compte : plus court pour l'administration."""
    if user.is_staff or user.is_superuser:
        return settings.SESSION_INACTIVITE_ADMIN_SECONDES
    return settings.SESSION_INACTIVITE_SECONDES


class InactiviteSessionMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            self._appliquer(request, delai_inactivite(request.user), settings.SESSION_DUREE_ABSOLUE_SECONDES)
        return self.get_response(request)

    @staticmethod
    def _appliquer(request, delai: int, duree_absolue: int) -> None:
        maintenant = time.time()
        debut = request.session.get(CLE_DEBUT)
        derniere = request.session.get(CLE_ACTIVITE)
        if duree_absolue > 0 and debut is not None and maintenant - debut > duree_absolue:
            logout(request)                         # vide la session ; la requête se poursuit en anonyme (redirection vers la connexion si la page l'exige)
        elif delai > 0 and derniere is not None and maintenant - derniere > delai:
            logout(request)
        else:
            InactiviteSessionMiddleware._horodater(request, maintenant, debut, derniere, delai)

    @staticmethod
    def _horodater(request, maintenant: float, debut, derniere, delai: int) -> None:
        if debut is None:
            request.session[CLE_DEBUT] = maintenant
        if derniere is None or maintenant - derniere >= min(PAS_ECRITURE_SECONDES, delai or PAS_ECRITURE_SECONDES):
            request.session[CLE_ACTIVITE] = maintenant
