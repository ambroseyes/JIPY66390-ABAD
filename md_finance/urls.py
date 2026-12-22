from django.urls import path


from md_finance import views, views_portefeuille


urlpatterns = [
    path('', views.index_md_finance, name='index_md_finance'),
    path('simulation-portefeuille/', views_portefeuille.simulation_portefeuille, name='simulation_portefeuille'),
    path('prets/', views.list_prets, name='list_prets'),
    path('prets/<int:pret_id>/echeances/', views.list_echeances, name='list_echeances'),

    #==========================URL PRET IMMO
    path(
        'ajouter-pretimmo/', 
        views.CreatePretImmo.as_view(), 
        name='ajouter_pret_md_finance'
    ),

    path(
        '<int:pret_id>/modifier-pretimmo/', 
        views.UpdatePretImmo.as_view(), 
        name='update_pret_immo'
    ),

    path(
        '<int:pret_id>/supprimer-pretimmo/', 
        views.DeletePretImmo.as_view(), 
        name='supprimer_pret_immo'
    ),

    #=============================URL ECHEANCE IMMO
    path(
        '<int:pret_id>/ajouter-echeanceimmo/', 
        views.CreateEcheancePretImmo.as_view(), 
        name='ajouter_echeance'
    ),

    path(
        '<int:pret_id>/pret/<int:echean_id>/modifier-echeanceimmo/', 
        views.UpdateEcheancePretImmo.as_view(), 
        name='update_echeance_immo'
    ),

    path(
        'pret/<int:echean_id>/supprimer-echeanceimmo/', 
        views.DeleteEcheancePretImmo.as_view(), 
        name='supprimer_echeance_immo'
    ),
]