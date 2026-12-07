from django.urls import path

from md_locative import views, views_finance

urlpatterns = [
    path('reglements/releve/', views_finance.releve_reglements, name='releve_reglements'),
    path('reglements/rapprochement/', views_finance.rapprochement_reglements, name='rapprochement_reglements'),
    path('locataires/', views.liste_locataires, name='liste_locataires'),
    path('locataires/ajouter', views.add_locataire, name='add_locataire'),
    path('locataires/<int:pk>/', views.detail_locataire, name='detail_locataire'),
    path('locataires/<int:pk>/modifier/', views.modifier_locataire, name='modifier_locataire'),
    path('locataires/<int:pk>/supprimer/', views.SupprimerLocataire.as_view(), name='supprimer_locataire'),

    path('baux/', views.liste_baux, name='liste_baux'),
    path('baux/ajouter', views.add_bail, name='add_bail'),
    path('baux/<int:pk>/', views.detail_bail, name='detail_bail'),
    path('baux/<int:pk>/modifier/', views.modifier_bail, name='modifier_bail'),
    path('baux/<int:pk>/supprimer/', views.SupprimerBail.as_view(), name='supprimer_bail'),

    path('baux/<int:pk>/loyers/', views.liste_loyers, name='liste_loyers'),
    path('baux/<int:pk>/loyers/completer', views.completer_echeancier, name='completer_echeancier'),
    path('loyers/<int:pk>/reglement', views.enregistrer_reglement, name='enregistrer_reglement'),
    path('loyers/<int:pk>/quittance.pdf', views.telecharger_quittance, name='telecharger_quittance'),
    path('relances/', views.liste_relances, name='liste_relances'),
    path('loyers/<int:pk>/relance/<int:niveau>/creer', views.creer_relance, name='creer_relance'),
    path('relances/<int:pk>/modifier', views.modifier_relance, name='modifier_relance'),
    path('relances/<int:pk>/valider/', views.valider_relance, name='valider_relance'),
    path('relances/<int:pk>/envoyee', views.marquer_relance_envoyee, name='marquer_relance_envoyee'),
    path('relances/<int:pk>/email', views.envoyer_relance_email, name='envoyer_relance_email'),
    path('relances/<int:pk>/relance.pdf', views.telecharger_relance, name='telecharger_relance'),
    path('relances/<int:pk>/supprimer/', views.SupprimerRelance.as_view(), name='supprimer_relance'),
    path('loyers/<int:pk>/supprimer-reglement/', views.SupprimerReglement.as_view(), name='supprimer_reglement'),
]
