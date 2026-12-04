"""Sessions en cache serveur (D-QA-2) : une erreur de Redis remonte au lieu d'être prise pour « session inconnue ».

Le moteur de Django traite TOUTE erreur de lecture comme une session absente : avec Redis en panne, chacun serait déconnecté en silence (redirection vers
la connexion) sans que rien ne dise pourquoi. Ici l'erreur de Redis remonte jusqu'au gestionnaire 500 du projet (`core.erreurs`) : 503 lisible.
Tout autre comportement (clé invalide, session expirée) reste celui de Django. Seul le chemin synchrone est repris : le projet n'a pas de vue asynchrone.
"""
import logging

from django.contrib.sessions.backends.cache import SessionStore as SessionStoreDjango
from redis.exceptions import RedisError

journal = logging.getLogger(__name__)


class SessionStore(SessionStoreDjango):
    def load(self):
        try:
            donnees = self._cache.get(self.cache_key)
        except RedisError:
            raise
        except Exception:   # noqa: BLE001 - même repli que Django (clé refusée par le cache : session vide), mais jamais en silence
            journal.warning("lecture de session refusée par le cache : session vide", exc_info=True)
            donnees = None
        if donnees is not None:
            return donnees
        self._session_key = None
        return {}
