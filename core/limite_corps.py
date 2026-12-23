"""Plafond de la taille d'un envoi de fichier AVANT lecture du corps (SEC-12) : Django ne plafonne pas les fichiers (`DATA_UPLOAD_MAX_MEMORY_SIZE` ne les couvre pas).

Un corps `multipart/form-data` dont la longueur annoncée dépasse la taille maximale d'un fichier plus une marge de formulaire est refusé (413) sans être lu ;
une longueur absente ou illisible l'est aussi (400). Le proxy (Caddy `request_body max_size`) fait de même en amont ; ce contrôle protège un accès direct à l'application.
"""
from django.conf import settings
from django.http import HttpResponse

MARGE_FORMULAIRE = 2 * 1024 * 1024
METHODES_AVEC_CORPS = frozenset({"POST", "PUT", "PATCH"})


class LimiteCorpsMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.method in METHODES_AVEC_CORPS and request.META.get("CONTENT_TYPE", "").lower().startswith("multipart/form-data"):
            try:
                longueur = int(request.META.get("CONTENT_LENGTH") or "")
            except ValueError:
                return HttpResponse("Requête invalide.", status=400, content_type="text/plain; charset=utf-8")
            if longueur < 0:
                return HttpResponse("Requête invalide.", status=400, content_type="text/plain; charset=utf-8")
            if longueur > settings.GED_TAILLE_MAX_OCTETS + MARGE_FORMULAIRE:
                return HttpResponse("Envoi trop volumineux.", status=413, content_type="text/plain; charset=utf-8")
        return self.get_response(request)
