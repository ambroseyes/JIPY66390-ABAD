from django.urls import path


from md_travaux import views


urlpatterns = [
    path(
        "", 
        views.index_travaux, 
        name="index_TRAVAUX"
    ),

    #====================================================================
    #=======================CRUD DOSSIER TRAVAUX=========================
    #====================================================================
    path(
        "dossiers-travaux/", 
        views.ListDossierTravaux.as_view(), 
        name="liste_dossier_travaux"
    ),
    path(
        "dossiers-travaux/ajouter", 
        views.CreateDossierTravaux.as_view(), 
        name="add_dossier_travaux"
    ),
    path(
        "dossiers-travaux/<str:id>/modifier", 
        views.UpdateDossierTravaux.as_view(), 
        name="update_dossier_travaux"
    ),
    path(
        "dossiers-travaux/<str:id>/supprimer", 
        views.DeleteDossierTravaux.as_view(), 
        name="supprimer_dossier_travaux"
    ),

    #====================================================================
    #=======================CRUD DOSSIER TRAVAUX=========================
    #====================================================================
    path(
        "demandes-devis/", 
        views.ListDossierTravaux.as_view(), 
        name="liste_demande_devis"
    ),
    path(
        "demandes-devis/ajouter", 
        views.CreateDossierTravaux.as_view(), 
        name="add_demande_devis"
    ),
    path(
        "demandes-devis/<str:id>/modifier", 
        views.UpdateDossierTravaux.as_view(), 
        name="update_demande_devis"
    ),
    path(
        "demandes-devis/<str:id>/supprimer", 
        views.DeleteDossierTravaux.as_view(), 
        name="supprimer_demande_devis"
    ),
]
