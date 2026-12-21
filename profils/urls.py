from django.urls import path

from profils import views

urlpatterns = [
    path("informations-personnelles/", views.informations_personnelles, name="profils_informations"),
    path("profil-professionnel/", views.profil_professionnel, name="profils_professionnel"),
    path("completer/", views.completer, name="profils_completer"),
]
