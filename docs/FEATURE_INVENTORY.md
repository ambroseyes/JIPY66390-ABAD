> **Historique (bandeau ajouté le 22/12/2026).** Document historique, ne pas utiliser pour l'état du code. Mesures au 22/12/2026 (commit `0b4d8d9`) : `md_etat_lieu` « SQUELETTE, 4 modèles, aucun écran, GELER » est périmé (8 modèles, 7 routes) ; les statuts de module datent du 24/11/2026 et n'ont pas été réalignés ligne à ligne, les lignes non citées ici sont **non vérifiées**. Référence à jour : `docs/conception_v2/` (dossier de conception v2, décrit `4de350a`, écarts mesurés dans `docs/conception_v2/ECARTS_DEPUIS_LE_DOSSIER.md`) et `docs/transformation/01_ARCHITECTURE_AS_IS.md`.

# FEATURE_INVENTORY — inventaire fonctionnel de JIPY66390-ABAD

Date : 24 novembre 2026. Les identifiants MOD-xx viennent du CDC v3.0 ; la correspondance avec le code reprend `AUDIT-01-gap-map.md`, **revérifiée contre le code actuel**.
Statuts : CONFIRMÉ PAR LE CODE · TESTÉ ET VALIDÉ · IMPLÉMENTÉ MAIS NON VALIDÉ · OBSERVÉ À L'EXÉCUTION · DÉDUIT · À VÉRIFIER · PROPOSÉ · BLOQUÉ.
Décision : CONSERVER · CORRIGER · REFACTORISER · REMPLACER · AJOUTER · GELER (règle du projet).

## 1. Fonctionnalités par module

| Module | Application | Statut réel | Ce qui existe | Ce qui manque ou est cassé | Décision |
|---|---|---|---|---|---|
| MOD-00 Conformité et preuve (**priorité**) | `md_conformite` | **EN COURS (Phase 5, GO du 2026-11-26) : P5.1, P5.2, P5.3, P5.5, lien avec la matrice et échéance suivante** | échéances saisies à la main (liste, saisie, modification, faite, rouvrir, suppression) et pièces jointes par la GED privée (RESTRICT), par agence, rôles, audit, alertes d'accueil, structure de la matrice réglementaire et moteur fail-closed (matrice VIDE), `TESTED` | contenu de la matrice validé par un juriste, branchement du moteur dans l'application, dossier de preuve (P5.4 suite et P5.5) | **AJOUTER** (P5.1 à P5.3 faits ; P5.4 et P5.5 attendent la matrice validée par un juriste) |
| MOD-04 GED | `md_GED` | **TESTÉ ET VALIDÉ** | classeurs, documents, stockage privé, téléchargement réservé, validation de fichier, unicité du classeur par compte | `FICHE_DOCUMENT.name` reste unique globalement ; pas de contrôle de type MIME ni d'antivirus (À VÉRIFIER) ; N+1 sur le comptage des documents | **CONSERVER**, corriger l'unicité |
| Mandats | `md_reg` | **TESTÉ ET VALIDÉ** | registre des mandats, projets de mandat, impression, propriétaires, suppression et transformation par POST confirmé | gabarit d'impression `mandat-gest.html` non référencé | **CONSERVER** |
| Accueil / MOD-12 | `annonces` | **TESTÉ ET VALIDÉ** (périmètre minimal) | tableau de bord d'échéances réelles (mandats, prêts, travaux) | source unique des règles d'échéance | **CONSERVER**, factoriser |
| MOD-11 Administration | `accounts` | IMPLÉMENTÉ MAIS NON VALIDÉ | inscription (3 profils), connexion, réinitialisation, compte, aide | **aucune agence, équipe ni rôle** ; aucun test dédié ; aucune limitation des tentatives ; e-mail unique non garanti en base | **CORRIGER** puis **AJOUTER** (Fondations) |
| Comptabilité de paramétrage | `md_cptable` | PARTIEL | classes, comptes, types, journaux, opérations diverses, API bancaire (CRUD complet) | aucune écriture ni équilibre ; `debit` et `credit` en texte ; clé privée de carte en clair (`cle_privee`) ; suppressions en GET (6) ; formulaires non restreints ; unicités globales | **CORRIGER** puis **REFACTORISER** (CRUD recopié, fichier de 879 lignes) |
| Prêts | `md_finance` | PARTIEL | prêts et échéances (CRUD) | aucun calcul d'amortissement ; `taux_interet` et `duree_pret` en texte ; suppressions en GET (2) ; formulaires non restreints | **CORRIGER** ; périmètre à confirmer (hors cœur de la proposition) |
| MOD-08 Extranet | `md_extranet` | **CASSÉ** (inscription) | création d'extranet, liste ; CRUD | l'inscription d'un propriétaire **plante** : elle lit `extranet_infos.username` et `.password`, champs qui n'existent pas ; **accès par id sans filtre de compte** ; suppression en GET | **CORRIGER** (sécurité d'abord) ; fonctionnalité à décider |
| MOD-06 Travaux et incidents | `md_travaux` | SQUELETTE hors dossier | dossier travaux (CRUD) | 14 modèles sans vue ; routes `demandes-devis/*` branchées sur les vues du dossier ; classes `*DemandeDevis` jamais routées ; gabarits `list_devis` et `list_ordre_serv` sans vue ; 2 suppressions en GET ; `print()` de débogage | **CORRIGER** l'existant ; **GELER** l'extension (v1.5) |
| MOD-01 Gestion locative | `md_locative` | **EN COURS (Phase 6, GO du 2026-11-24, sans entretiens)** | locataires (P6.1), baux (P6.2) loyers (P6.3 : échéancier, règlements, alertes d'accueil) , quittances PDF (P6.4) et relances de loyers impayés (P6.5) : par agence, rôles, audit, `TESTED` ; propriétaire | indexation, validation juridique des quittances et des relances, envoi réel d'e-mails (désactivé) ; 10 autres modèles sans écran | à valider avec de vrais utilisateurs (REQ-DEC-02 non levée) |
| MOD-02 États des lieux | `md_etat_lieu` | SQUELETTE | 4 modèles | aucun écran | **GELER** (v1.5) |
| MOD-03 Syndic et copropriété | `md_syndic` | SQUELETTE | 2 modèles (un nom chacun) | tout | **GELER** jusqu'à la décision du segment |
| MOD-05 Transaction | `md_transaction` | VIDE | rien | tout | **GELER** (invariant stratégique) |
| MOD-07 Saisonnier | — | ABSENT | rien | tout | **GELER** (invariant stratégique) |
| MOD-09 IA et données qui apprennent | — | NON DISPONIBLE | rien | aucune donnée à apprendre | **DIFFÉRER** (invariant stratégique) |
| MOD-10 Automatisation | — | NON DISPONIBLE | seul le calcul d'échéances à l'affichage | tâches planifiées, notifications, relances | **AJOUTER** après MOD-00 |

## 2. Fonctionnalités transverses existantes

| Fonction | Statut | Preuve |
|---|---|---|
| Authentification obligatoire sur les vues métier (`login_required` ou mixin) | CONFIRMÉ PAR LE CODE | 88 occurrences [R] |
| Isolation en lecture des listes | TESTÉ ET VALIDÉ | `test_data_isolation.py` (10 listes) [V] |
| CSRF : aucune vue exemptée | TESTÉ ET VALIDÉ | `test_csrf.py` (3) [V] |
| Charte et contrastes AA calculés | TESTÉ ET VALIDÉ | `test_design_tokens.py` (5) [V] |
| Aucune donnée inventée à l'écran | TESTÉ ET VALIDÉ | `test_home.py` |
| Import CSV ou Excel, OCR, export de dossier de preuve | NON DISPONIBLE | aucune trace |

## 3. Fonctionnalités incomplètes ou mortes à traiter explicitement

1. **Inscription extranet** : plante (`AttributeError` sur `username`) et enverrait un mot de passe par e-mail. À corriger ou à désactiver : **décision D5**.
2. **`md_travaux`** : copies mortes des vues de devis ; 14 modèles sans écran ; `FICHE_INFOS_CONTACT_EXTRANET.__str__` référence un attribut inexistant (`md_locative/models.py:165`, erreur dans l'administration).
3. **`md_locative`** : application sans écran dont presque tout dépend (cf. `ARCHITECTURE_AS_IS.md` §6).
4. **Gabarits orphelins** : `mandat-gest.html`, `landing-page.html`, `404_page.html`, `403_csrf.html` (à vérifier), `list_devis.html`, `list_ordre_serv.html`, une page de réinitialisation HTML statique en doublon.

Aucune fonctionnalité ne doit être supprimée avant l'analyse d'impact de ses dépendances (règle absolue du CLAUDE.md).
