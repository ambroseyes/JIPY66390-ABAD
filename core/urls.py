from django.urls import path

from core import health, views

urlpatterns = [
    path("healthz/", health.healthz, name="healthz"),
    path("XXL-IMMO/equipe/", views.equipe_membres, name="equipe_membres"),
    path("XXL-IMMO/equipe/inviter/", views.equipe_inviter, name="equipe_inviter"),
    path("XXL-IMMO/equipe/invitations/<int:pk>/revoquer/", views.equipe_revoquer_invitation,
         name="equipe_revoquer_invitation"),
    path("invitation/<str:jeton>/", views.equipe_accepter_invitation, name="equipe_accepter_invitation"),
]
