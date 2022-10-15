from django.urls import path


from md_GED import views


urlpatterns = [
    path(
        '', 
        views.index_GED, 
        name="index_GED"
    ),
    
    #====================================================================
    #=======================CRUD CLASSES========================
    #====================================================================
    path(
        'classesGD/', 
        views.ListClasseGD.as_view(), 
        name="list_classGD"
    ),
    path(
        'classesGD/ajouter', 
        views.CreateClasseGD.as_view(), 
        name="add_classGD"
    ),
    path(
        'classesGD/<int:GED_id>/modifier/', 
        views.UpdateClasseGD.as_view(), 
        name="update_classGD"
    ),
    path(
        'classesGD/<int:GED_id>/supprimer/', 
        views.DeleteClasseGD.as_view(), 
        name="supprimer_classGD"
    ),

    #====================================================================
    #=======================CRUD DOCUMENTS GED========================
    #====================================================================
    path(
        'docsGD/', 
        views.ListDocGD.as_view(), 
        name="list_docGD"
    ),
    path(
        'docsGD/ajouter', 
        views.CreateDocGD.as_view(), 
        name="add_docGD"
    ),
    path(
        'docsGD/<int:doc_id>/modifier/', 
        views.UpdateDocGD.as_view(), 
        name="update_docGD"
    ),
    path(
        'docsGD/<int:doc_id>/supprimer/', 
        views.DeleteDocGD.as_view(), 
        name="supprimer_docGD"
    ),
]