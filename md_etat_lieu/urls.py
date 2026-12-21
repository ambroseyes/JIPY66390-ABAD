from django.urls import path

from md_etat_lieu import views

urlpatterns = [
    path('baux/<int:pk>/', views.etats_du_bail, name='etats_du_bail'),
    path('<int:pk>/', views.detail_etat_lieux, name='detail_etat_lieux'),
    path('<int:pk>/valider/', views.valider_etat_lieux, name='valider_etat_lieux'),
    path('<int:pk>/export.csv', views.exporter_etat_lieux, name='exporter_etat_lieux'),
    path('pieces/<int:pk>/', views.piece_etat_lieux, name='piece_etat_lieux'),
    path('reserves/<int:pk>/lever/', views.lever_reserve_etat_lieux, name='lever_reserve_etat_lieux'),
    path('photos/<int:pk>/', views.photo_etat_lieux, name='photo_etat_lieux'),
]
