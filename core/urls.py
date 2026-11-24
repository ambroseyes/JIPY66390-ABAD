from django.urls import path

from core import health, views

urlpatterns = [
    path("healthz/", health.healthz, name="healthz"),
    path("XXL-IMMO/equipe/", views.equipe_membres, name="equipe_membres"),
    path("XXL-IMMO/equipe/inviter/", views.equipe_inviter, name="equipe_inviter"),
    path("XXL-IMMO/equipe/invitations/<int:pk>/revoquer/", views.equipe_revoquer_invitation,
         name="equipe_revoquer_invitation"),
    path("XXL-IMMO/equipe/membres/<int:pk>/role/", views.equipe_changer_role, name="equipe_changer_role"),
    path("XXL-IMMO/equipe/membres/<int:pk>/desactiver/", views.equipe_desactiver_membre, name="equipe_desactiver_membre"),
    path("XXL-IMMO/equipe/membres/<int:pk>/reactiver/", views.equipe_reactiver_membre, name="equipe_reactiver_membre"),
    path("invitation/<str:jeton>/", views.equipe_accepter_invitation, name="equipe_accepter_invitation"),
]
