from django.urls import path

from md_GED import views

urlpatterns = [
    path('', views.index_ged, name="index_GED"),

    path('classesGD/', views.liste_classeurs, name="list_classGD"),
    path('classesGD/ajouter', views.add_classeur, name="add_classGD"),
    path('classesGD/<int:ged_id>/modifier/', views.update_classeur, name="update_classGD"),
    path('classesGD/<int:ged_id>/supprimer/', views.supprimer_classeur, name="supprimer_classGD"),

    path('docsGD/', views.liste_documents, name="list_docGD"),
    path('docsGD/ajouter', views.add_document, name="add_docGD"),
    path('docsGD/<int:doc_id>/modifier/', views.update_document, name="update_docGD"),
    path('docsGD/<int:doc_id>/supprimer/', views.supprimer_document, name="supprimer_docGD"),
    path('docsGD/<int:doc_id>/telecharger/', views.telecharger_document, name="telecharger_docGD"),
]
