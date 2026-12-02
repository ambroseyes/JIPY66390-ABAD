"""Les sondes `/healthz/` et `/readyz/` sont servies AVANT les sessions et l'authentification.

Sans cela, une base en panne fait échouer la lecture de la session (stockée en base) avant que la sonde ne s'exécute : elle répondrait 500
au lieu du 503 qui dit « pas prêt ». Placé juste après l'observabilité (identifiant de requête et métriques conservés), avant tout le reste.
Une sonde n'a besoin ni de session, ni de contrôle d'hôte, ni de redirection HTTPS : elle est interrogée par l'infrastructure, souvent par
l'adresse interne du conteneur.
"""
from core import health

SONDES = {"/healthz/": health.healthz, "/readyz/": health.readyz}


class SondesMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        sonde = SONDES.get(request.path_info)
        if sonde is not None:
            return sonde(request)
        return self.get_response(request)
