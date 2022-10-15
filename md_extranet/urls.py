from django.urls import path


from md_extranet import views


urlpatterns = [
    path(
        '', 
        views.index_EXTRANET, 
        name="index_EXTRANET"
    ),

    
    #====================================================================
    #=======================CRUD EXTRANET========================
    #====================================================================
    path(
        'extranets/', 
        views.ListExtranet.as_view(), 
        name="list_extranet"
    ),
    path(
        'extranets/ajouter', 
        views.CreateExtranet.as_view(), 
        name="add_extranet"
    ),
    path(
        'extranets/<int:extra_id>/modifier/', 
        views.UpdateExtranet.as_view(), 
        name="update_extranet"
    ),
    path(
        'extranets/<int:extra_id>/supprimer/', 
        views.DeleteExtranet.as_view(), 
        name="supprimer_extranet"
    ),


    #====================================================================
    #=======================INSCRIPTION EXTRANET========================
    #====================================================================
    path(
        'extranets/inscription/', 
        views.InscriptionExtranet.as_view(), 
        name="inscription_extranet"
    ),

    path(
        'extranets/inscription/<int:user_id>/', 
        views.InscriptionExtranet.as_view(), 
        name="inscription_extranet"
    ),

    path(
        'extranets/desinscription/<int:user_id>/', 
        views.DesinscriptionExtranet.as_view(), 
        name="desinscrireExtranet"
    ),

]