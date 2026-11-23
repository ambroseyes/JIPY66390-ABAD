from django.urls import path

from md_reg import views

urlpatterns = [
    path('', views.index_md_reg, name='index_reg'),

    # Mandats de gestion
    path('liste-mandat', views.liste_mandat, name='liste_mandat'),
    path('mandats', views.index_md_reg_mandats, name='index_md_reg_mandats'),
    path('mandat/ajouter', views.add_mandat_reg, name='add_mandat_reg'),
    path('mandat/<int:pk>/modifier/', views.modifier_mandat_reg, name='modifier_mandat_reg'),
    path('mandat/<int:pk>/supprimer/', views.supprimer_mandat_reg, name='supprimer_mandat_reg'),

    # Projets de mandat
    path('liste-projects-mandat', views.liste_projet_mandat, name='liste_projet_mandat'),
    path('porjets-mandat', views.index_md_reg_projet_mandats, name='index_md_reg_projet_mandats'),
    path('projet-mandat/ajouter', views.add_proj_mandat_reg, name='add_proj_mandat_reg'),
    path('projet-mandat/<int:pk>/modifier/', views.modifier_proj_mandat_reg, name='modifier_proj_mandat_reg'),
    path('projet-mandat/<int:pk>/supprimer', views.proj_supprimer_mandat_reg, name='proj_supprimer_mandat_reg'),
    path('projet-mandat/<int:pk>/transforme-mandat', views.transform_projet_mandat_en_mandat,
         name='transform_projet_mandat_en_mandat'),

    # Propriétaires
    path('proprietaires/', views.liste_proprietaires, name='liste_proprietaires'),
    path('proprietaires/ajouter', views.add_proprietaire, name='add_proprietaire'),
]
