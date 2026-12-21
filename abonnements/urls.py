from django.urls import path

from abonnements import views_offre

urlpatterns = [
    path("abonnement/", views_offre.offre, name="offre_abonnement"),
    path("abonnement/changer/", views_offre.changer, name="offre_changer"),
]
