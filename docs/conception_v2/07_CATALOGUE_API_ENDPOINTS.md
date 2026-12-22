# 07 — Catalogue des endpoints (généré depuis le code)

> Généré depuis `src/urls.py` et les `urls.py` de chaque application. Branche `livraison/v2-premium`. **CONFIRMÉ PAR LE CODE**.
> Toutes les routes métier sont sous authentification (`login_required`/mixin) sauf le portail externe (jeton), les webhooks de paiement et les sondes.

## Préfixes de montage (`src/urls.py`)

- `/` → `abonnements`
- `/` → `accounts`
- `/` → `core`
- `/` → `identites`
- `/` → `comptes`
- `/XXL-IMMO/` → `annonces`
- `/XXL-IMMO/md_GED/` → `md_GED`
- `/XXL-IMMO/md_conformite/` → `md_conformite`
- `/XXL-IMMO/md_cptable/` → `md_cptable`
- `/XXL-IMMO/md_etat_lieu/` → `md_etat_lieu`
- `/XXL-IMMO/md_extranet/` → `md_extranet`
- `/XXL-IMMO/md_finance/` → `md_finance`
- `/XXL-IMMO/md_locative/` → `md_locative`
- `/XXL-IMMO/md_reg/` → `md_reg`
- `/XXL-IMMO/md_travaux/` → `md_travaux`
- `/XXL-IMMO/mon-compte/` → `profils`

## Routes directes racine

- `/admin/` — 
- `/paiements/<slug:code>/notification/` — paiement_notification

## `abonnements` — préfixe `/` (4 routes)

| Chemin complet | Nom | Intention HTTP |
|---|---|---|
| `/abonnement/` | offre_abonnement | GET |
| `/abonnement/changer/` | offre_changer | GET |
| `/abonnement/resilier/` | offre_resilier | GET |
| `/abonnement/renouveler/` | offre_renouveler | GET |

## `accounts` — préfixe `/` (15 routes)

| Chemin complet | Nom | Intention HTTP |
|---|---|---|
| `/` | accounts_login | GET |
| `/XXL-IMMO` | accounts_login | GET |
| `/logout/` | accounts_logout | GET |
| `/XXL-IMMO/mon-compte/` | accounts_mon_compte | GET |
| `/XXL-IMMO/aide/` | aide | GET |
| `/conditions-generales/nouvelle-version/` | reacceptation_cgu | GET |
| `/conditions-generales/nouvelle-version/refus/` | reacceptation_cgu_refus | GET |
| `/creation-comptes/` | — | GET |
| `/creer-comptes/particulier` | — | GET/POST (créer) |
| `/creer-comptes/pro` | — | GET/POST (créer) |
| `/creer-comptes/entreprise` | — | GET/POST (créer) |
| `/reinitialiser-mot-de-passe/` | — | GET |
| `/reinitialiser-mot-de-passe/fait/` | — | GET |
| `/reinitialiser-mot-de-passe/<uidb64>/<token>/` | — | GET |
| `/reinitialisation/reuissi/` | — | GET |

## `annonces` — préfixe `/XXL-IMMO/` (1 routes)

| Chemin complet | Nom | Intention HTTP |
|---|---|---|
| `/XXL-IMMO/accueil` | — | GET |

## `comptes` — préfixe `/` (8 routes)

| Chemin complet | Nom | Intention HTTP |
|---|---|---|
| `/compte/evolution/` | comptes_evolution | GET |
| `/compte/evolution/<slug:scenario>/appliquer/` | comptes_evolution_appliquer | GET |
| `/compte/organisation/` | comptes_organisation | GET |
| `/compte/organisation/membres/<int:membre_id>/promouvoir/` | comptes_promouvoir | GET |
| `/compte/organisation/rejoindre/<str:jeton>/` | comptes_rejoindre | GET |
| `/compte/organisation/quitter/` | comptes_quitter | GET |
| `/compte/organisation/transferer/` | comptes_transferer | GET |
| `/compte/organisation/invitations/<int:invitation_id>/revoquer/` | comptes_revoquer_invitation | POST |

## `core` — préfixe `/` (29 routes)

| Chemin complet | Nom | Intention HTTP |
|---|---|---|
| `/healthz/` | healthz | GET |
| `/readyz/` | readyz | GET |
| `/metrics/` | metrics | GET |
| `/XXL-IMMO/equipe/` | equipe_membres | GET |
| `/XXL-IMMO/equipe/inviter/` | equipe_inviter | GET |
| `/XXL-IMMO/equipe/invitations/<int:pk>/revoquer/` | — | POST |
| `/XXL-IMMO/equipe/membres/<int:pk>/role/` | equipe_changer_role | GET |
| `/XXL-IMMO/equipe/membres/<int:pk>/desactiver/` | equipe_desactiver_membre | GET |
| `/XXL-IMMO/equipe/membres/<int:pk>/retirer/` | equipe_retirer_membre | GET |
| `/XXL-IMMO/equipe/membres/<int:pk>/reactiver/` | equipe_reactiver_membre | GET |
| `/XXL-IMMO/graphe/` | graphe_recherche | GET |
| `/XXL-IMMO/graphe/bien/<int:pk>/` | graphe_bien | GET |
| `/XXL-IMMO/graphe/qualite/` | graphe_qualite | GET |
| `/XXL-IMMO/graphe/contexte/` | graphe_contexte | GET |
| `/XXL-IMMO/equipe/roles/` | equipe_roles | GET |
| `/XXL-IMMO/equipe/roles/<int:pk>/supprimer/` | equipe_supprimer_role | POST (suppr.) |
| `/XXL-IMMO/equipe/membres/<int:pk>/role-agence/` | equipe_attribuer_role | GET |
| `/XXL-IMMO/mes-agences/` | mes_agences | GET |
| `/XXL-IMMO/mes-agences/<int:organisation_id>/choisir/` | mes_agences_choisir | GET |
| `/XXL-IMMO/mon-compte/sessions/` | sessions_liste | GET |
| `/XXL-IMMO/mon-compte/sessions/<int:pk>/fermer/` | sessions_fermer | GET |
| `/XXL-IMMO/mon-compte/sessions/fermer-autres/` | sessions_fermer_autres | GET |
| `/XXL-IMMO/taches/` | taches_liste | GET |
| `/XXL-IMMO/taches/autonomie/` | taches_reglages | GET |
| `/XXL-IMMO/taches/<uuid:pk>/<str:decision>/` | taches_decider | GET |
| `/XXL-IMMO/maintenance/` | maintenance_tableau | GET |
| `/XXL-IMMO/maintenance/taches/creer/` | maintenance_creer_tache | GET/POST (créer) |
| `/XXL-IMMO/maintenance/taches/<uuid:pk>/acquitter/` | maintenance_acquitter_tache | GET |
| `/invitation/<str:jeton>/` | equipe_accepter_invitation | GET |

## `identites` — préfixe `/` (8 routes)

| Chemin complet | Nom | Intention HTTP |
|---|---|---|
| `/identites/inscription/` | identites_inscription | GET |
| `/identites/methodes/` | identites_methodes | GET |
| `/identites/verifier/` | identites_reauth | GET |
| `/identites/<slug:code>/connexion` | identites_connexion | GET |
| `/identites/<slug:code>/retour` | identites_retour | GET |
| `/identites/<slug:code>/lier` | identites_lier | GET |
| `/identites/<slug:code>/delier` | identites_delier | GET |
| `/identites/<slug:code>/verifier` | identites_verifier | GET |

## `md_GED` — préfixe `/XXL-IMMO/md_GED/` (10 routes)

| Chemin complet | Nom | Intention HTTP |
|---|---|---|
| `/XXL-IMMO/md_GED/` | index_GED | GET |
| `/XXL-IMMO/md_GED/classesGD/` | list_classGD | GET |
| `/XXL-IMMO/md_GED/classesGD/ajouter` | add_classGD | GET/POST (créer) |
| `/XXL-IMMO/md_GED/classesGD/<int:ged_id>/modifier/` | update_classGD | GET/POST (éditer) |
| `/XXL-IMMO/md_GED/classesGD/<int:ged_id>/supprimer/` | supprimer_classGD | POST (suppr.) |
| `/XXL-IMMO/md_GED/docsGD/` | list_docGD | GET |
| `/XXL-IMMO/md_GED/docsGD/ajouter` | add_docGD | GET/POST (créer) |
| `/XXL-IMMO/md_GED/docsGD/<int:doc_id>/modifier/` | update_docGD | GET/POST (éditer) |
| `/XXL-IMMO/md_GED/docsGD/<int:doc_id>/supprimer/` | supprimer_docGD | POST (suppr.) |
| `/XXL-IMMO/md_GED/docsGD/<int:doc_id>/telecharger/` | telecharger_docGD | GET (fichier) |

## `md_conformite` — préfixe `/XXL-IMMO/md_conformite/` (10 routes)

| Chemin complet | Nom | Intention HTTP |
|---|---|---|
| `/XXL-IMMO/md_conformite/echeances/` | liste_echeances_conformite | GET |
| `/XXL-IMMO/md_conformite/echeances/ajouter` | add_echeance_conformite | GET/POST (créer) |
| `/XXL-IMMO/md_conformite/echeances/<int:pk>/` | detail_echeance_conformite | GET |
| `/XXL-IMMO/md_conformite/echeances/<int:pk>/dossier-preuve` | dossier_preuve_echeance | GET |
| `/XXL-IMMO/md_conformite/echeances/<int:pk>/regle/relier` | relier_echeance_regle | GET |
| `/XXL-IMMO/md_conformite/echeances/<int:pk>/regle/detacher` | detacher_echeance_regle | GET |
| `/XXL-IMMO/md_conformite/echeances/<int:pk>/modifier/` | modifier_echeance_conformite | GET/POST (éditer) |
| `/XXL-IMMO/md_conformite/echeances/<int:pk>/faite` | marquer_echeance_faite | GET |
| `/XXL-IMMO/md_conformite/echeances/<int:pk>/rouvrir` | rouvrir_echeance_conformite | GET |
| `/XXL-IMMO/md_conformite/echeances/<int:pk>/supprimer/` | supprimer_echeance_conformite | POST (suppr.) |

## `md_cptable` — préfixe `/XXL-IMMO/md_cptable/` (27 routes)

| Chemin complet | Nom | Intention HTTP |
|---|---|---|
| `/XXL-IMMO/md_cptable/grand-livre/` | grand_livre | GET |
| `/XXL-IMMO/md_cptable/grand-livre/compte/<int:compte_id>/` | detail_compte_grand_livre | GET |
| `/XXL-IMMO/md_cptable/` | — | GET |
| `/XXL-IMMO/md_cptable/classes-comptable/` | — | GET |
| `/XXL-IMMO/md_cptable/classes-comptable/ajouter` | — | GET/POST (créer) |
| `/XXL-IMMO/md_cptable/classes-comptable/<int:classe_id>/modifier/` | — | GET/POST (éditer) |
| `/XXL-IMMO/md_cptable/classes-comptable/<int:classe_id>/supprimer/` | — | POST (suppr.) |
| `/XXL-IMMO/md_cptable/comptes-comptable/` | — | GET |
| `/XXL-IMMO/md_cptable/comptes-comptable/ajouter` | — | GET/POST (créer) |
| `/XXL-IMMO/md_cptable/comptes-comptable/<int:cpt_id>/modifier/` | — | GET/POST (éditer) |
| `/XXL-IMMO/md_cptable/comptes-comptable/<int:cpt_id>/supprimer/` | — | POST (suppr.) |
| `/XXL-IMMO/md_cptable/type-comptabilite/` | — | GET |
| `/XXL-IMMO/md_cptable/type-comptabilite/ajouter` | — | GET/POST (créer) |
| `/XXL-IMMO/md_cptable/type-comptabilite/<int:typcpt_id>/modifier/` | — | GET/POST (éditer) |
| `/XXL-IMMO/md_cptable/type-comptabilite/<int:typcpt_id>/supprimer/` | — | POST (suppr.) |
| `/XXL-IMMO/md_cptable/journal-comptable/` | — | GET |
| `/XXL-IMMO/md_cptable/journal-comptable/ajouter` | — | GET/POST (créer) |
| `/XXL-IMMO/md_cptable/journal-comptable/<int:journal_id>/modifier/` | — | GET/POST (éditer) |
| `/XXL-IMMO/md_cptable/journal-comptable/<int:journal_id>/supprimer/` | — | POST (suppr.) |
| `/XXL-IMMO/md_cptable/od-comptable/` | — | GET |
| `/XXL-IMMO/md_cptable/od-comptable/ajouter` | — | GET/POST (créer) |
| `/XXL-IMMO/md_cptable/od-comptable/<int:od_id>/modifier/` | — | GET/POST (éditer) |
| `/XXL-IMMO/md_cptable/od-comptable/<int:od_id>/supprimer/` | — | POST (suppr.) |
| `/XXL-IMMO/md_cptable/api-bancaire/` | — | GET |
| `/XXL-IMMO/md_cptable/api-bancaire/ajouter` | — | GET/POST (créer) |
| `/XXL-IMMO/md_cptable/api-bancaire/<int:api_id>/modifier/` | — | GET/POST (éditer) |
| `/XXL-IMMO/md_cptable/api-bancaire/<int:api_id>/supprimer/` | — | POST (suppr.) |

## `md_etat_lieu` — préfixe `/XXL-IMMO/md_etat_lieu/` (7 routes)

| Chemin complet | Nom | Intention HTTP |
|---|---|---|
| `/XXL-IMMO/md_etat_lieu/baux/<int:pk>/` | etats_du_bail | GET |
| `/XXL-IMMO/md_etat_lieu/<int:pk>/` | detail_etat_lieux | GET |
| `/XXL-IMMO/md_etat_lieu/<int:pk>/valider/` | valider_etat_lieux | POST (valider) |
| `/XXL-IMMO/md_etat_lieu/<int:pk>/export.csv` | exporter_etat_lieux | GET (export) |
| `/XXL-IMMO/md_etat_lieu/pieces/<int:pk>/` | piece_etat_lieux | GET |
| `/XXL-IMMO/md_etat_lieu/reserves/<int:pk>/lever/` | lever_reserve_etat_lieux | GET |
| `/XXL-IMMO/md_etat_lieu/photos/<int:pk>/` | photo_etat_lieux | GET |

## `md_extranet` — préfixe `/XXL-IMMO/md_extranet/` (8 routes)

| Chemin complet | Nom | Intention HTTP |
|---|---|---|
| `/XXL-IMMO/md_extranet/` | — | GET |
| `/XXL-IMMO/md_extranet/extranets/` | — | GET |
| `/XXL-IMMO/md_extranet/extranets/ajouter` | — | GET/POST (créer) |
| `/XXL-IMMO/md_extranet/extranets/<int:extra_id>/modifier/` | — | GET/POST (éditer) |
| `/XXL-IMMO/md_extranet/extranets/<int:extra_id>/supprimer/` | — | POST (suppr.) |
| `/XXL-IMMO/md_extranet/extranets/inscription/` | — | GET |
| `/XXL-IMMO/md_extranet/extranets/inscription/<int:user_id>/` | — | GET |
| `/XXL-IMMO/md_extranet/extranets/desinscription/<int:user_id>/` | — | GET |

## `md_finance` — préfixe `/XXL-IMMO/md_finance/` (10 routes)

| Chemin complet | Nom | Intention HTTP |
|---|---|---|
| `/XXL-IMMO/md_finance/` | index_md_finance | GET |
| `/XXL-IMMO/md_finance/simulation-portefeuille/` | simulation_portefeuille | GET |
| `/XXL-IMMO/md_finance/prets/` | list_prets | GET |
| `/XXL-IMMO/md_finance/prets/<int:pret_id>/echeances/` | list_echeances | GET |
| `/XXL-IMMO/md_finance/ajouter-pretimmo/` | — | GET/POST (créer) |
| `/XXL-IMMO/md_finance/<int:pret_id>/modifier-pretimmo/` | — | GET/POST (éditer) |
| `/XXL-IMMO/md_finance/<int:pret_id>/supprimer-pretimmo/` | — | POST (suppr.) |
| `/XXL-IMMO/md_finance/<int:pret_id>/ajouter-echeanceimmo/` | — | GET/POST (créer) |
| `/XXL-IMMO/md_finance/<int:pret_id>/pret/<int:echean_id>/modifier-echeanceimmo/` | — | GET/POST (éditer) |
| `/XXL-IMMO/md_finance/pret/<int:echean_id>/supprimer-echeanceimmo/` | — | POST (suppr.) |

## `md_locative` — préfixe `/XXL-IMMO/md_locative/` (56 routes)

| Chemin complet | Nom | Intention HTTP |
|---|---|---|
| `/XXL-IMMO/md_locative/reglements/releve/` | releve_reglements | POST |
| `/XXL-IMMO/md_locative/reglements/releve.csv` | releve_reglements_csv | GET (export) |
| `/XXL-IMMO/md_locative/reglements/releve.xlsx` | releve_reglements_xlsx | GET (export) |
| `/XXL-IMMO/md_locative/reglements/releve.pdf` | releve_reglements_pdf | GET (PDF) |
| `/XXL-IMMO/md_locative/reglements/tresorerie/` | tresorerie_previsionnelle | POST |
| `/XXL-IMMO/md_locative/reglements/rentabilite/` | variation_rentabilite | POST |
| `/XXL-IMMO/md_locative/reglements/rapprochement/` | rapprochement_reglements | POST |
| `/XXL-IMMO/md_locative/biens/` | liste_biens | GET |
| `/XXL-IMMO/md_locative/biens/ajouter` | add_bien | GET/POST (créer) |
| `/XXL-IMMO/md_locative/biens/<int:pk>/modifier/` | modifier_bien | GET/POST (éditer) |
| `/XXL-IMMO/md_locative/biens/<int:pk>/supprimer/` | supprimer_bien | POST (suppr.) |
| `/XXL-IMMO/md_locative/types-de-bail/` | liste_types_bail | GET |
| `/XXL-IMMO/md_locative/types-de-bail/ajouter` | add_type_bail | GET/POST (créer) |
| `/XXL-IMMO/md_locative/types-de-bail/<int:pk>/modifier/` | modifier_type_bail | GET/POST (éditer) |
| `/XXL-IMMO/md_locative/types-de-bail/<int:pk>/supprimer/` | supprimer_type_bail | POST (suppr.) |
| `/XXL-IMMO/md_locative/lieux/` | liste_lieux | GET |
| `/XXL-IMMO/md_locative/lieux/ajouter` | add_lieu | GET/POST (créer) |
| `/XXL-IMMO/md_locative/lieux/<int:pk>/modifier/` | modifier_lieu | GET/POST (éditer) |
| `/XXL-IMMO/md_locative/lieux/<int:pk>/supprimer/` | supprimer_lieu | POST (suppr.) |
| `/XXL-IMMO/md_locative/locataires/` | liste_locataires | GET |
| `/XXL-IMMO/md_locative/locataires/ajouter` | add_locataire | GET/POST (créer) |
| `/XXL-IMMO/md_locative/locataires/<int:pk>/` | detail_locataire | GET |
| `/XXL-IMMO/md_locative/locataires/<int:pk>/modifier/` | modifier_locataire | GET/POST (éditer) |
| `/XXL-IMMO/md_locative/locataires/<int:pk>/supprimer/` | supprimer_locataire | POST (suppr.) |
| `/XXL-IMMO/md_locative/baux/` | liste_baux | GET |
| `/XXL-IMMO/md_locative/baux/ajouter` | add_bail | GET/POST (créer) |
| `/XXL-IMMO/md_locative/baux/<int:pk>/` | detail_bail | GET |
| `/XXL-IMMO/md_locative/baux/<int:pk>/modifier/` | modifier_bail | GET/POST (éditer) |
| `/XXL-IMMO/md_locative/baux/<int:pk>/supprimer/` | supprimer_bail | POST (suppr.) |
| `/XXL-IMMO/md_locative/baux/<int:pk>/cycle/<slug:operation>/` | operation_bail | GET |
| `/XXL-IMMO/md_locative/entrees/ajouter` | ajouter_entree | GET/POST (créer) |
| `/XXL-IMMO/md_locative/entrees/<int:pk>/` | detail_entree | GET |
| `/XXL-IMMO/md_locative/entrees/<int:pk>/reprendre/` | reprendre_entree | GET |
| `/XXL-IMMO/md_locative/baux/<int:pk>/acces/` | acces_du_bail | GET |
| `/XXL-IMMO/md_locative/acces/<int:pk>/revoquer/` | revoquer_acces | POST |
| `/XXL-IMMO/md_locative/portail/<str:jeton>/` | portail_accueil | GET |
| `/XXL-IMMO/md_locative/portail/<str:jeton>/documents/<int:document_pk>/` | portail_document | GET |
| `/XXL-IMMO/md_locative/baux/<int:pk>/loyers/` | liste_loyers | GET |
| `/XXL-IMMO/md_locative/baux/<int:pk>/loyers/completer` | completer_echeancier | GET |
| `/XXL-IMMO/md_locative/loyers/<int:pk>/reglement` | enregistrer_reglement | POST |
| `/XXL-IMMO/md_locative/loyers/<int:pk>/solde/` | solde_loyer | GET |
| `/XXL-IMMO/md_locative/baux/<int:pk>/depot/` | depot_bail | GET |
| `/XXL-IMMO/md_locative/baux/depots/<int:pk>/` | lecture_bail | GET |
| `/XXL-IMMO/md_locative/baux/depots/<int:pk>/fichier/` | telecharger_depot_bail | GET (fichier) |
| `/XXL-IMMO/md_locative/baux/champs/<int:pk>/confirmer/` | confirmer_champ_bail | GET |
| `/XXL-IMMO/md_locative/loyers/questions/` | questions_loyers | GET |
| `/XXL-IMMO/md_locative/loyers/<int:pk>/quittance.pdf` | telecharger_quittance | GET (fichier) |
| `/XXL-IMMO/md_locative/relances/` | liste_relances | POST/GET |
| `/XXL-IMMO/md_locative/loyers/<int:pk>/relance/<int:niveau>/creer` | creer_relance | GET/POST (créer) |
| `/XXL-IMMO/md_locative/relances/<int:pk>/modifier` | modifier_relance | GET/POST (éditer) |
| `/XXL-IMMO/md_locative/relances/<int:pk>/valider/` | valider_relance | POST (valider) |
| `/XXL-IMMO/md_locative/relances/<int:pk>/envoyee` | marquer_relance_envoyee | POST/GET |
| `/XXL-IMMO/md_locative/relances/<int:pk>/email` | envoyer_relance_email | POST/GET |
| `/XXL-IMMO/md_locative/relances/<int:pk>/relance.pdf` | telecharger_relance | GET (fichier) |
| `/XXL-IMMO/md_locative/relances/<int:pk>/supprimer/` | supprimer_relance | POST (suppr.) |
| `/XXL-IMMO/md_locative/loyers/<int:pk>/supprimer-reglement/` | supprimer_reglement | POST (suppr.) |

## `md_reg` — préfixe `/XXL-IMMO/md_reg/` (14 routes)

| Chemin complet | Nom | Intention HTTP |
|---|---|---|
| `/XXL-IMMO/md_reg/` | index_reg | GET |
| `/XXL-IMMO/md_reg/liste-mandat` | liste_mandat | GET |
| `/XXL-IMMO/md_reg/mandats` | index_md_reg_mandats | GET |
| `/XXL-IMMO/md_reg/mandat/ajouter` | add_mandat_reg | GET/POST (créer) |
| `/XXL-IMMO/md_reg/mandat/<int:pk>/modifier/` | modifier_mandat_reg | GET/POST (éditer) |
| `/XXL-IMMO/md_reg/mandat/<int:pk>/supprimer/` | supprimer_mandat_reg | POST (suppr.) |
| `/XXL-IMMO/md_reg/liste-projects-mandat` | liste_projet_mandat | GET |
| `/XXL-IMMO/md_reg/porjets-mandat` | index_md_reg_projet_mandats | GET |
| `/XXL-IMMO/md_reg/projet-mandat/ajouter` | add_proj_mandat_reg | GET/POST (créer) |
| `/XXL-IMMO/md_reg/projet-mandat/<int:pk>/modifier/` | modifier_proj_mandat_reg | GET/POST (éditer) |
| `/XXL-IMMO/md_reg/projet-mandat/<int:pk>/supprimer` | proj_supprimer_mandat_reg | POST (suppr.) |
| `/XXL-IMMO/md_reg/projet-mandat/<int:pk>/transforme-mandat` | — | GET |
| `/XXL-IMMO/md_reg/proprietaires/` | liste_proprietaires | GET |
| `/XXL-IMMO/md_reg/proprietaires/ajouter` | add_proprietaire | GET/POST (créer) |

## `md_travaux` — préfixe `/XXL-IMMO/md_travaux/` (13 routes)

| Chemin complet | Nom | Intention HTTP |
|---|---|---|
| `/XXL-IMMO/md_travaux/types-travaux/` | liste_types_travaux | GET |
| `/XXL-IMMO/md_travaux/types-travaux/ajouter` | add_type_travaux | GET/POST (créer) |
| `/XXL-IMMO/md_travaux/types-travaux/<int:pk>/modifier/` | modifier_type_travaux | GET/POST (éditer) |
| `/XXL-IMMO/md_travaux/types-travaux/<int:pk>/supprimer/` | supprimer_type_travaux | POST (suppr.) |
| `/XXL-IMMO/md_travaux/` | — | GET |
| `/XXL-IMMO/md_travaux/dossiers-travaux/` | — | GET |
| `/XXL-IMMO/md_travaux/dossiers-travaux/ajouter` | — | GET/POST (créer) |
| `/XXL-IMMO/md_travaux/dossiers-travaux/<int:id>/modifier` | — | GET/POST (éditer) |
| `/XXL-IMMO/md_travaux/dossiers-travaux/<int:id>/supprimer` | — | POST (suppr.) |
| `/XXL-IMMO/md_travaux/demandes-devis/` | — | GET |
| `/XXL-IMMO/md_travaux/demandes-devis/ajouter` | — | GET/POST (créer) |
| `/XXL-IMMO/md_travaux/demandes-devis/<int:id>/modifier` | — | GET/POST (éditer) |
| `/XXL-IMMO/md_travaux/demandes-devis/<int:id>/supprimer` | — | POST (suppr.) |

## `profils` — préfixe `/XXL-IMMO/mon-compte/` (3 routes)

| Chemin complet | Nom | Intention HTTP |
|---|---|---|
| `/XXL-IMMO/mon-compte/informations-personnelles/` | profils_informations | GET |
| `/XXL-IMMO/mon-compte/profil-professionnel/` | profils_professionnel | GET |
| `/XXL-IMMO/mon-compte/completer/` | profils_completer | GET |

**Total : 223 routes applicatives (hors admin Django).**