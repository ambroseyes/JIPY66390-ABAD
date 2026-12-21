"""Ré-authentification récente : un horodatage en session, posé à l'ouverture de session ou après vérification du mot de passe / d'une identité."""
import time

from django.conf import settings

CLE_SESSION = "identites_authentifie_a"
DUREE_PAR_DEFAUT = 600


def duree() -> int:
    return int(getattr(settings, "IDENTITES_REAUTH_SECONDES", DUREE_PAR_DEFAUT))


def marquer(request) -> None:
    request.session[CLE_SESSION] = int(time.time())


def est_recente(request) -> bool:
    horodatage = request.session.get(CLE_SESSION)
    return isinstance(horodatage, int) and 0 <= time.time() - horodatage <= duree()
