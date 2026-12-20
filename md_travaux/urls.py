from django.urls import path


from md_locative import views_referentiels as ref
from md_travaux import views


urlpatterns = [
    path("types-travaux/", ref.liste_types_travaux, name="liste_types_travaux"),
    path("types-travaux/ajouter", ref.add_type_travaux, name="add_type_travaux"),
    path("types-travaux/<int:pk>/modifier/", ref.modifier_type_travaux, name="modifier_type_travaux"),
    path("types-travaux/<int:pk>/supprimer/", ref.SupprimerTypeTravaux, name="supprimer_type_travaux"),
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
        "dossiers-travaux/<int:id>/modifier", 
        views.UpdateDossierTravaux.as_view(), 
        name="update_dossier_travaux"
    ),
    path(
        "dossiers-travaux/<int:id>/supprimer", 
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
        "demandes-devis/<int:id>/modifier", 
        views.UpdateDossierTravaux.as_view(), 
        name="update_demande_devis"
    ),
    path(
        "demandes-devis/<int:id>/supprimer", 
        views.DeleteDossierTravaux.as_view(), 
        name="supprimer_demande_devis"
    ),
]
