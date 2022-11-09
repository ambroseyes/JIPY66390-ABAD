from django.urls import path

from md_reg import views


urlpatterns = [
    path(
        '', 
        views.index_md_reg, 
        name='index_reg'
    ),

    path(
        'liste-projects-mandat', 
        views.liste_projet_mandat, 
        name='liste_projet_mandat'
    ),

    path(
        'liste-mandat', 
        views.liste_mandat, 
        name='liste_mandat'
    ),



    #=================CRUD PROJECT DE MANDAT DE  GESTION====================
    path(
        'porjets-mandat', 
        views.index_md_reg_projet_mandats, 
        name='index_md_reg_projet_mandats'
    ),

    path(
        'projet-mandat/ajouter', 
        views.add_proj_mandat_reg, 
        name='add_proj_mandat_reg'
    ),

    path(
        'projet-mandat/<int:pk>/modifier/', 
        views.ProjetMandatUpdateView.as_view(), 
        name='modifier_proj_mandat_reg'
    ),
    
    path('projet-mandat/<int:pk>/supprimer', 
        views.DeleteProjetMandatView.as_view(), 
        name='proj_supprimer_mandat_reg'
    ),

    path('projet-mandat/<int:pk>/transforme-mandat', 
        views.TransformProjetMandatView.as_view(), 
        name='transform_projet_mandat_en_mandat'
    ),

    #=================CRUD MANDAT DE GESTION================================
    path(
        'mandats', 
        views.index_md_reg_mandats, 
        name='index_md_reg_mandats'
    ),

    path(
        'mandat/ajouter', 
        views.add_mandat_reg, 
        name='add_mandat_reg'
    ),

    path(
        'mandat/<int:pk>/modifier/', 
        views.MandatUpdateView.as_view(), 
        name='modifier_mandat_reg'
    ),
    
    path(
        'mandat/<int:pk>/supprimer/', 
        views.DeleteMandatView.as_view(), 
        name='supprimer_mandat_reg'
    ),

    #===============================AJAX REQUEST==================
    path(
        'mandat/get_adress_prorio/', 
        views.get_adress_prorio, 
        name='get_adress_prorio'
    )
]
