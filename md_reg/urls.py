from django.urls import path

from md_reg import views


urlpatterns = [
    path(
        '', 
        views.index_mandat_reg, 
        name='index_reg'
    ),

    #=================CRUD PROJECT DE MANDAT DE  GESTION====================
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
    
    path('projet-mandat/<int:projet_id>/supprimer', 
        views.proj_supprimer_mandat_reg, 
        name='proj_supprimer_mandat_reg'
    ),

    path('projet-mandat/<int:projet_id>/transforme-mandat', 
        views.transform_projet_mandat_en_mandat, 
        name='transform_projet_mandat_en_mandat'
    ),

    #=================CRUD MANDAT DE GESTION================================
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
        views.supprimer_mandat_reg, 
        name='supprimer_mandat_reg'
    ),

    #===============================AJAX REQUEST==================
    path(
        'mandat/get_adress_prorio/', 
        views.get_adress_prorio, 
        name='get_adress_prorio'
    )
]
