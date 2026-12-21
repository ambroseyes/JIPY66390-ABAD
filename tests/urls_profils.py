"""Configuration d'URL réservée aux tests du profil progressif : les vraies routes plus deux opérations protégées par `profil_requis`."""
from django.http import HttpResponse
from django.urls import include, path
from django.views import View

from profils.acces import ProfilRequisMixin, profil_requis


@profil_requis("alertes_sms")
def activer_sms(request):
    return HttpResponse("sms activés")


class Souscrire(ProfilRequisMixin, View):
    fonctionnalite_requise = "souscrire_offre"

    def get(self, request):
        return HttpResponse("offre souscrite")


urlpatterns = [
    path("test/sms/", activer_sms, name="test_sms"),
    path("test/souscrire/", Souscrire.as_view(), name="test_souscrire"),
    path("", include("src.urls")),
]
