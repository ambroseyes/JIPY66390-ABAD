from django.urls import path

from comptes import views

urlpatterns = [
    path("compte/evolution/", views.evolution, name="comptes_evolution"),
    path("compte/evolution/<slug:scenario>/appliquer/", views.evolution_appliquer, name="comptes_evolution_appliquer"),
    path("compte/organisation/", views.organisation, name="comptes_organisation"),
    path("compte/organisation/membres/<int:membre_id>/promouvoir/", views.promouvoir, name="comptes_promouvoir"),
    path("compte/organisation/rejoindre/<str:jeton>/", views.rejoindre, name="comptes_rejoindre"),
    path("compte/organisation/quitter/", views.quitter, name="comptes_quitter"),
    path("compte/organisation/transferer/", views.transferer, name="comptes_transferer"),
    path("compte/organisation/invitations/<int:invitation_id>/revoquer/", views.revoquer_invitation, name="comptes_revoquer_invitation"),
]
