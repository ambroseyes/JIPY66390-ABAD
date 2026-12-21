from django.urls import path

from md_locative import views, views_finance, views_solde
from md_locative import views_referentiels as ref

urlpatterns = [
    path('reglements/releve/', views_finance.releve_reglements, name='releve_reglements'),
    path('reglements/releve.csv', views_finance.releve_reglements_csv, name='releve_reglements_csv'),
    path('reglements/releve.xlsx', views_finance.releve_reglements_xlsx, name='releve_reglements_xlsx'),
    path('reglements/rapprochement/', views_finance.rapprochement_reglements, name='rapprochement_reglements'),
    path('biens/', ref.liste_biens, name='liste_biens'),
    path('biens/ajouter', ref.add_bien, name='add_bien'),
    path('biens/<int:pk>/modifier/', ref.modifier_bien, name='modifier_bien'),
    path('biens/<int:pk>/supprimer/', ref.SupprimerBien, name='supprimer_bien'),
    path('types-de-bail/', ref.liste_types_bail, name='liste_types_bail'),
    path('types-de-bail/ajouter', ref.add_type_bail, name='add_type_bail'),
    path('types-de-bail/<int:pk>/modifier/', ref.modifier_type_bail, name='modifier_type_bail'),
    path('types-de-bail/<int:pk>/supprimer/', ref.SupprimerTypeBail, name='supprimer_type_bail'),
    path('lieux/', ref.liste_lieux, name='liste_lieux'),
    path('lieux/ajouter', ref.add_lieu, name='add_lieu'),
    path('lieux/<int:pk>/modifier/', ref.modifier_lieu, name='modifier_lieu'),
    path('lieux/<int:pk>/supprimer/', ref.SupprimerLieu, name='supprimer_lieu'),
    path('locataires/', views.liste_locataires, name='liste_locataires'),
    path('locataires/ajouter', views.add_locataire, name='add_locataire'),
    path('locataires/<int:pk>/', views.detail_locataire, name='detail_locataire'),
    path('locataires/<int:pk>/modifier/', views.modifier_locataire, name='modifier_locataire'),
    path('locataires/<int:pk>/supprimer/', views.SupprimerLocataire.as_view(), name='supprimer_locataire'),

    path('baux/', views.liste_baux, name='liste_baux'),
    path('baux/ajouter', views.add_bail, name='add_bail'),
    path('baux/<int:pk>/', views.detail_bail, name='detail_bail'),
    path('baux/<int:pk>/modifier/', views.modifier_bail, name='modifier_bail'),
    path('baux/<int:pk>/supprimer/', views.SupprimerBail.as_view(), name='supprimer_bail'),

    path('baux/<int:pk>/loyers/', views.liste_loyers, name='liste_loyers'),
    path('baux/<int:pk>/loyers/completer', views.completer_echeancier, name='completer_echeancier'),
    path('loyers/<int:pk>/reglement', views.enregistrer_reglement, name='enregistrer_reglement'),
    path('loyers/<int:pk>/solde/', views_solde.solde_loyer, name='solde_loyer'),
    path('loyers/<int:pk>/quittance.pdf', views.telecharger_quittance, name='telecharger_quittance'),
    path('relances/', views.liste_relances, name='liste_relances'),
    path('loyers/<int:pk>/relance/<int:niveau>/creer', views.creer_relance, name='creer_relance'),
    path('relances/<int:pk>/modifier', views.modifier_relance, name='modifier_relance'),
    path('relances/<int:pk>/valider/', views.valider_relance, name='valider_relance'),
    path('relances/<int:pk>/envoyee', views.marquer_relance_envoyee, name='marquer_relance_envoyee'),
    path('relances/<int:pk>/email', views.envoyer_relance_email, name='envoyer_relance_email'),
    path('relances/<int:pk>/relance.pdf', views.telecharger_relance, name='telecharger_relance'),
    path('relances/<int:pk>/supprimer/', views.SupprimerRelance.as_view(), name='supprimer_relance'),
    path('loyers/<int:pk>/supprimer-reglement/', views.SupprimerReglement.as_view(), name='supprimer_reglement'),
]
