from django.urls import path

from md_conformite import views

urlpatterns = [
    path('echeances/', views.liste_echeances_conformite, name='liste_echeances_conformite'),
    path('echeances/ajouter', views.add_echeance_conformite, name='add_echeance_conformite'),
    path('echeances/<int:pk>/', views.detail_echeance_conformite, name='detail_echeance_conformite'),
    path('echeances/<int:pk>/modifier/', views.modifier_echeance_conformite, name='modifier_echeance_conformite'),
    path('echeances/<int:pk>/faite', views.marquer_echeance_faite, name='marquer_echeance_faite'),
    path('echeances/<int:pk>/rouvrir', views.rouvrir_echeance_conformite, name='rouvrir_echeance_conformite'),
    path('echeances/<int:pk>/supprimer/', views.SupprimerEcheanceConformite.as_view(), name='supprimer_echeance_conformite'),
]
