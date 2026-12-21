from django.urls import path

from abonnements import views_offre

urlpatterns = [
    path("abonnement/", views_offre.offre, name="offre_abonnement"),
    path("abonnement/changer/", views_offre.changer, name="offre_changer"),
    path("abonnement/resilier/", views_offre.resilier_vue, name="offre_resilier"),
    path("abonnement/renouveler/", views_offre.renouveler_vue, name="offre_renouveler"),
]
