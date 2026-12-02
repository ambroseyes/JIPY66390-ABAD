from django.urls import path


from md_cptable import views, views_grand_livre

urlpatterns = [
    path('grand-livre/', views_grand_livre.grand_livre, name='grand_livre'),
    path('grand-livre/compte/<int:compte_id>/', views_grand_livre.detail_compte, name='detail_compte_grand_livre'),
    path(
        '', 
        views.index_md_comptable, 
        name="index_md_comptable"
    ),

    #====================================================================
    #=======================CRUD CLASSE COMPTABLE========================
    #====================================================================
    path(
        'classes-comptable/', 
        views.ListClasseComptable.as_view(), 
        name="list_classe_comptable"
    ),
    path(
        'classes-comptable/ajouter', 
        views.CreateClasseComptable.as_view(), 
        name="add_classe_comptable"
    ),
    path(
        'classes-comptable/<int:classe_id>/modifier/', 
        views.UpdateClasseComptable.as_view(), 
        name="update_classe_comptable"
    ),
    path(
        'classes-comptable/<int:classe_id>/supprimer/', 
        views.DeleteClasseComptable.as_view(), 
        name="supprimer_classe_comptable"
    ),

    #====================================================================
    #=======================CRUD COMPTE COMPTABLE========================
    #====================================================================
    path(
        'comptes-comptable/', 
        views.ListCptComptable.as_view(), 
        name="list_cpt_comptable"
    ),
    path(
        'comptes-comptable/ajouter', 
        views.CreateCptComptable.as_view(), 
        name="add_cpt_comptable"
    ),
    path(
        'comptes-comptable/<int:cpt_id>/modifier/', 
        views.UpdateCptComptable.as_view(), 
        name="update_cpt_comptable"
    ),
    path(
        'comptes-comptable/<int:cpt_id>/supprimer/', 
        views.DeleteCptComptable.as_view(), 
        name="supprimer_cpt_comptable"
    ),
    
    #====================================================================
    #=======================CRUD TYPE COMPTABILITE========================
    #====================================================================
    path(
        'type-comptabilite/', 
        views.ListTypeCptComptable.as_view(), 
        name="list_typCpt_comptable"
    ),
    path(
        'type-comptabilite/ajouter', 
        views.CreateTypeCptComptable.as_view(), 
        name="add_typCpt_comptable"
    ),
    path(
        'type-comptabilite/<int:typcpt_id>/modifier/', 
        views.UpdateTypeCptComptable.as_view(), 
        name="update_typCpt_comptable"
    ),
    path(
        'type-comptabilite/<int:typcpt_id>/supprimer/', 
        views.DeleteTypeCptComptable.as_view(), 
        name="supprimer_typCpt_comptable"
    ),

    #====================================================================
    #=======================CRUD JOURNAL COMPTABLE========================
    #====================================================================
    path(
        'journal-comptable/', 
        views.ListJournalCptComptable.as_view(), 
        name="list_journalCpt_comptable"
    ),
    path(
        'journal-comptable/ajouter', 
        views.CreateJournalCptComptable.as_view(), 
        name="add_journalCpt_comptable"
    ),
    path(
        'journal-comptable/<int:journal_id>/modifier/', 
        views.UpdateJournalCptComptable.as_view(), 
        name="update_journalCpt_comptable"
    ),
    path(
        'journal-comptable/<int:journal_id>/supprimer/', 
        views.DeleteJournalCptComptable.as_view(), 
        name="supprimer_journalCpt_comptable"
    ),


    #====================================================================
    #=======================CRUD OPÉRATION DIVERSE COMPTABLE========================
    #====================================================================
    path(
        'od-comptable/', 
        views.ListOdComptable.as_view(), 
        name="list_ODCpt_comptable"
    ),
    path(
        'od-comptable/ajouter', 
        views.CreateOdComptable.as_view(), 
        name="add_ODCpt_comptable"
    ),
    path(
        'od-comptable/<int:od_id>/modifier/', 
        views.UpdateOdComptable.as_view(), 
        name="update_ODCpt_comptable"
    ),
    path(
        'od-comptable/<int:od_id>/supprimer/', 
        views.DeleteOdCptComptable.as_view(), 
        name="supprimer_ODCpt_comptable"
    ),  


    #====================================================================
    #=======================CRUD APIs BANCAIRES COMPTABLE========================
    #====================================================================
    path(
        'api-bancaire/', 
        views.ListAPIs.as_view(), 
        name="list_APIs"
    ),
    path(
        'api-bancaire/ajouter', 
        views.CreateAPIs.as_view(), 
        name="add_APIs"
    ),
    path(
        'api-bancaire/<int:api_id>/modifier/', 
        views.UpdateAPIs.as_view(), 
        name="update_APIs"
    ),
    path(
        'api-bancaire/<int:api_id>/supprimer/', 
        views.DeleteAPIs.as_view(), 
        name="supprimer_APIs"
    ), 
]

