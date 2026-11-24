from django.urls import path

from md_locative import views

urlpatterns = [
    path('locataires/', views.liste_locataires, name='liste_locataires'),
    path('locataires/ajouter', views.add_locataire, name='add_locataire'),
    path('locataires/<int:pk>/modifier/', views.modifier_locataire, name='modifier_locataire'),
    path('locataires/<int:pk>/supprimer/', views.SupprimerLocataire.as_view(), name='supprimer_locataire'),

    path('baux/', views.liste_baux, name='liste_baux'),
    path('baux/ajouter', views.add_bail, name='add_bail'),
    path('baux/<int:pk>/modifier/', views.modifier_bail, name='modifier_bail'),
    path('baux/<int:pk>/supprimer/', views.SupprimerBail.as_view(), name='supprimer_bail'),

    path('baux/<int:pk>/loyers/', views.liste_loyers, name='liste_loyers'),
    path('baux/<int:pk>/loyers/completer', views.completer_echeancier, name='completer_echeancier'),
    path('loyers/<int:pk>/reglement', views.enregistrer_reglement, name='enregistrer_reglement'),
    path('loyers/<int:pk>/quittance.pdf', views.telecharger_quittance, name='telecharger_quittance'),
    path('loyers/<int:pk>/supprimer-reglement/', views.SupprimerReglement.as_view(), name='supprimer_reglement'),
]
