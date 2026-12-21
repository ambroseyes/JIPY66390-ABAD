from django.urls import path

from identites import views

urlpatterns = [
    path("identites/inscription/", views.inscription, name="identites_inscription"),
    path("identites/methodes/", views.methodes, name="identites_methodes"),
    path("identites/verifier/", views.reauth_page, name="identites_reauth"),
    path("identites/<slug:code>/connexion", views.connexion, name="identites_connexion"),
    path("identites/<slug:code>/retour", views.retour, name="identites_retour"),
    path("identites/<slug:code>/lier", views.lier, name="identites_lier"),
    path("identites/<slug:code>/delier", views.delier, name="identites_delier"),
    path("identites/<slug:code>/verifier", views.verifier, name="identites_verifier"),
]
