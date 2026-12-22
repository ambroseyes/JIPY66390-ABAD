"""SEC-10 : fin de session après une période d'inactivité (SESSION_INACTIVITE_SECONDES, 0 = désactivé, comportement historique).

L'horodatage de dernière activité vit dans la session ; il est réécrit au plus une fois par minute pour ne pas écrire la session à chaque requête.
Une session sans horodatage (ouverte avant l'activation) est horodatée, pas fermée.
"""
import time

from django.conf import settings
from django.contrib.auth import logout

CLE_ACTIVITE = "_derniere_activite"
PAS_ECRITURE_SECONDES = 60


class InactiviteSessionMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        delai = settings.SESSION_INACTIVITE_SECONDES
        if delai > 0 and request.user.is_authenticated:
            self._appliquer(request, delai)
        return self.get_response(request)

    @staticmethod
    def _appliquer(request, delai: int) -> None:
        maintenant = time.time()
        derniere = request.session.get(CLE_ACTIVITE)
        if derniere is not None and maintenant - derniere > delai:
            logout(request)                         # vide la session ; la requête se poursuit en anonyme (redirection vers la connexion si la page l'exige)
        elif derniere is None or maintenant - derniere >= min(PAS_ECRITURE_SECONDES, delai):
            request.session[CLE_ACTIVITE] = maintenant
