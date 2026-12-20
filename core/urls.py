from django.urls import path

from core import (
    health,
    views,
    views_graphe,
    views_maintenance,
    views_sessions,
    views_taches,
)
from core.juridique import PAGES

urlpatterns = [
    *(path(page.adresse, views.document_juridique, {"type": page.type}, name=page.nom_de_route) for page in PAGES),
    path("healthz/", health.healthz, name="healthz"),
    path("readyz/", health.readyz, name="readyz"),
    path("metrics/", health.metrics, name="metrics"),
    path("XXL-IMMO/equipe/", views.equipe_membres, name="equipe_membres"),
    path("XXL-IMMO/equipe/inviter/", views.equipe_inviter, name="equipe_inviter"),
    path("XXL-IMMO/equipe/invitations/<int:pk>/revoquer/", views.equipe_revoquer_invitation,
         name="equipe_revoquer_invitation"),
    path("XXL-IMMO/equipe/membres/<int:pk>/role/", views.equipe_changer_role, name="equipe_changer_role"),
    path("XXL-IMMO/equipe/membres/<int:pk>/desactiver/", views.equipe_desactiver_membre, name="equipe_desactiver_membre"),
    path("XXL-IMMO/equipe/membres/<int:pk>/reactiver/", views.equipe_reactiver_membre, name="equipe_reactiver_membre"),
    path("XXL-IMMO/graphe/", views_graphe.recherche, name="graphe_recherche"),
    path("XXL-IMMO/graphe/bien/<int:pk>/", views_graphe.fiche_bien, name="graphe_bien"),
    path("XXL-IMMO/graphe/qualite/", views_graphe.qualite, name="graphe_qualite"),
    path("XXL-IMMO/graphe/contexte/", views_graphe.contexte, name="graphe_contexte"),
    path("XXL-IMMO/equipe/roles/", views.equipe_roles, name="equipe_roles"),
    path("XXL-IMMO/equipe/roles/<int:pk>/supprimer/", views.equipe_supprimer_role, name="equipe_supprimer_role"),
    path("XXL-IMMO/equipe/membres/<int:pk>/role-agence/", views.equipe_attribuer_role, name="equipe_attribuer_role"),
    path("XXL-IMMO/mon-compte/sessions/", views_sessions.liste, name="sessions_liste"),
    path("XXL-IMMO/mon-compte/sessions/<int:pk>/fermer/", views_sessions.fermer, name="sessions_fermer"),
    path("XXL-IMMO/mon-compte/sessions/fermer-autres/", views_sessions.fermer_autres, name="sessions_fermer_autres"),
    path("XXL-IMMO/taches/", views_taches.liste, name="taches_liste"),
    path("XXL-IMMO/taches/autonomie/", views_taches.reglages, name="taches_reglages"),
    path("XXL-IMMO/taches/<uuid:pk>/<str:decision>/", views_taches.decider, name="taches_decider"),
    path("XXL-IMMO/maintenance/", views_maintenance.tableau, name="maintenance_tableau"),
    path("XXL-IMMO/maintenance/taches/creer/", views_maintenance.creer_tache, name="maintenance_creer_tache"),
    path("XXL-IMMO/maintenance/taches/<uuid:pk>/acquitter/", views_maintenance.acquitter_tache, name="maintenance_acquitter_tache"),
    path("invitation/<str:jeton>/", views.equipe_accepter_invitation, name="equipe_accepter_invitation"),
]
