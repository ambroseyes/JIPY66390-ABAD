from django.urls import path

from md_conformite import views, views_preuve

urlpatterns = [
    path('echeances/', views.liste_echeances_conformite, name='liste_echeances_conformite'),
    path('echeances/ajouter', views.add_echeance_conformite, name='add_echeance_conformite'),
    path('echeances/<int:pk>/', views.detail_echeance_conformite, name='detail_echeance_conformite'),
    path('echeances/<int:pk>/dossier-preuve', views_preuve.dossier_preuve_echeance, name='dossier_preuve_echeance'),
    path('echeances/<int:pk>/regle/relier', views.relier_echeance_regle, name='relier_echeance_regle'),
    path('echeances/<int:pk>/regle/detacher', views.detacher_echeance_regle, name='detacher_echeance_regle'),
    path('echeances/<int:pk>/modifier/', views.modifier_echeance_conformite, name='modifier_echeance_conformite'),
    path('echeances/<int:pk>/faite', views.marquer_echeance_faite, name='marquer_echeance_faite'),
    path('echeances/<int:pk>/rouvrir', views.rouvrir_echeance_conformite, name='rouvrir_echeance_conformite'),
    path('echeances/<int:pk>/supprimer/', views.SupprimerEcheanceConformite.as_view(), name='supprimer_echeance_conformite'),
]
