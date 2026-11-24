# 01 — Audit fonctionnel

Date : 24 novembre 2026 · Mission 1 : aucun code modifié.
Preuves : **[V]** vérifié par moi (commande, exécution, analyse syntaxique) · **[R]** relevé par relecture de code, non revérifié. Gravité : CRITICAL · HIGH · MEDIUM · LOW · INFO.
Complément : `docs/FEATURE_INVENTORY.md` (décisions CONSERVER, CORRIGER, GELER…) et `docs/ARCHITECTURE_AS_IS.md`.

## 1. Synthèse par catégorie

| Catégorie | Fonctionnalités |
|---|---|
| **Pleinement opérationnelles et testées** | registre des mandats (liste, ajout, modification, suppression par POST confirmé, impression) · projets de mandat et transformation · GED (classeurs, documents, téléchargement privé) · accueil (échéances réelles) |
| **Opérationnelles, non testées** | inscription et connexion (3 profils) · réinitialisation du mot de passe · plan comptable (classes, comptes, types, journaux) · opérations diverses · API de paiement bancaire · prêts et échéances · extranet (création et liste) · dossiers travaux |
| **Partiellement opérationnelles** | comptabilité (CRUD sans écriture à double entrée) · prêts (CRUD sans calcul d'amortissement) · travaux (un modèle sur 15 a des écrans) |
| **Cassées** | inscription et désinscription d'un propriétaire à l'extranet (plante sur des champs inexistants) |
| **Uniquement structurelles** | `md_locative` (12 modèles), `md_etat_lieu` (4), `md_syndic` (2) : modèles sans écran ni route |
| **Vides** | `md_transaction` (20 lignes) |
| **Non reliées au système** | routes `demandes-devis/*` branchées sur les vues du dossier ; gabarits `list_devis` et `list_ordre_serv` sans vue ; classes `*DemandeDevis` jamais routées ; page de réinitialisation HTML statique en doublon |
| **Redondantes** | CRUD recopié (≈ 20 classes) ; deux gabarits de messages ; deux modèles nommés `FICHE_AUTRE_INFOS` ; trois profils aux champs répétés |
| **Inutilisées (À VÉRIFIER avant tout retrait)** | `FICHE_TYPE_COMPTABILITE`, `FICHE_NUMEROTATION_ORDRE_SERVICE`, `FICHE_AUTRE_USER`, `TYPE_BAIL`, `FICHE_PHOTO`, `FICHE_CARNET_BORD`, `Module` (usage peu clair) |
| **Inexistantes mais nécessaires** | agence, équipe, rôles · piste d'audit · MOD-00 (échéances, pièces, preuves) · import CSV ou Excel · tâches planifiées et relances · gestion locative complète (locataires, baux, loyers, quittances) |

## 2. Détail par fonctionnalité

Colonnes : **Données et règles** = données manipulées et règles métier présentes ; **Interactions** = modules en lien.

| # | Fonctionnalité | Module | Finalité et utilisateurs | Données et règles | Interactions | État | Bugs et limites | Améliorations |
|---|---|---|---|---|---|---|---|---|
| F1 | Inscription (particulier, professionnel, entreprise) | `accounts` | créer un compte ; tout visiteur | 3 profils ; e-mail unique par validation de formulaire seulement | génère `Module`, `ConditionUser` | opérationnelle, non testée | e-mail unique non garanti en base [V] ; aucune limitation d'abus [R] ; SIRET stocké en petit entier (HIGH au passage à PostgreSQL, cf. 04) ; 3 vues d'inscription quasi identiques [V] | un seul profil typé ; test ; limitation |
| F2 | Connexion et déconnexion | `accounts` | accéder à l'application | sessions Django | tous | opérationnelle, non testée | aucune limitation des tentatives [R] ; pas de `?next=` [R] ; `redirect` sans `return` [R] | limitation ; `next` |
| F3 | Réinitialisation du mot de passe | `accounts` | récupérer l'accès | 4 vues Django | e-mail | opérationnelle, non testée | une page statique en doublon avec images en chemin relatif cassé [R] | retirer le doublon après analyse |
| F4 | Accueil et échéances | `annonces` | voir ce qui est urgent ; connecté | mandats expirés, échéances de prêt, travaux en retard, calculés à l'affichage ; « rien d'inventé » | `md_reg`, `md_finance`, `md_travaux`, `md_GED` | **TESTÉE** (14 tests) | règle d'échéance dupliquée avec `md_reg` [R] | source unique ; tâches planifiées |
| F5 | Registre des mandats | `md_reg` | tenir le registre légal ; agent | mandats, honoraires ; numéro unique par compte ; dates contrôlées au formulaire | propriétaires, GED | **TESTÉE** (25 tests) | pas de CHECK en base sur les dates ; montants et taux en texte [R] ; gabarit d'impression non référencé [R] | types décimaux ; CHECK |
| F6 | Projets de mandat → mandat | `md_reg` | préparer puis valider un mandat | transformation par POST confirmé | idem | **TESTÉE** | — | — |
| F7 | Propriétaires (création, liste) | `md_reg`, `md_locative` | référentiel des mandants | unicité `(user, email)` ; `user` nullable | mandats, extranet | opérationnelle, testée en partie | lignes sans `user` possibles (NULL) [R] | `user` obligatoire après reprise |
| F8 | GED : classeurs | `md_GED` | ranger les documents | unicité du nom par compte | documents | **TESTÉE** | — | — |
| F9 | GED : documents | `md_GED` | déposer, télécharger, supprimer ; propriétaire | fichier privé ; extensions en liste blanche ; 10 Mo ; téléchargement réservé | classeurs, biens, baux (6 liens) | **TESTÉE** (23 tests) | `name` unique globalement ; liens en `DO_NOTHING` ; pas de contrôle MIME ni d'antivirus [R] ; N+1 sur le comptage [R] | unicité par compte ; `PROTECT` ; hash |
| F10 | Plan comptable (classes, comptes, types) | `md_cptable` | paramétrer la comptabilité | CRUD ; codes uniques globaux | journaux, OD | opérationnelle, listes testées en isolation | suppression en GET ; formulaires non restreints ; unicités globales [V] | cf. 03 et 04 |
| F11 | Journaux comptables | `md_cptable` | idem | CRUD | OD | opérationnelle | idem | idem |
| F12 | Opérations diverses | `md_cptable` | saisir des écritures | une ligne, `debit` et `credit` en texte ; **aucun équilibre** | comptes, journaux, propriétaire | **partielle** | pas de double entrée ; `CASCADE` : supprimer un compte efface les écritures [V] | noyau d'écritures (cf. 04) |
| F13 | API de paiement bancaire | `md_cptable` | enregistrer des clés d'accès | `cle_privee` en clair | — | opérationnelle | clé privée stockée et **affichée** [V] | chiffrement ou coffre ; ne jamais réafficher |
| F14 | Prêts immobiliers | `md_finance` | suivre les emprunts | `taux_interet` et `duree_pret` en texte | comptes, bien, propriétaire | **partielle** | pas de calcul d'amortissement ; `CASCADE` ; suppression en GET | types ; calcul |
| F15 | Échéances de prêt | `md_finance` | suivre les remboursements | `numero_echeance` **unique globalement** [V] | prêt | **partielle** | la seconde création d'un prêt échouera sur le n° 1 | unicité `(prêt, numéro)` |
| F16 | Extranet : création et liste | `md_extranet` | espace pour propriétaires | nom, téléphones en entier, tous uniques globaux | propriétaires | opérationnelle, non testée | téléphones en entier (zéro initial perdu ; débordement possible à 32 bits) ; suppression en GET | `CharField` ; unicité par compte |
| F17 | **Extranet : inscription et désinscription d'un propriétaire** | `md_extranet` | donner un accès | génère un mot de passe aléatoire | e-mail | **CASSÉE** | plante sur `extranet_infos.username` inexistant [V] ; accès par id sans filtre de compte [V] | décision D5 ; filtrer d'abord |
| F18 | Dossiers travaux | `md_travaux` | suivre des chantiers | 14 modèles liés, 1 seul avec écran | propriétaire, bien, devis | **partielle** | menu : 3 liens vers la mauvaise page [V] ; `print()` de débogage [V] ; `KeyError` possible [V] | cf. 05 |
| F19 | Demandes de devis, sinistres, interventions, ordres de service, équipements | `md_travaux` | idem | modèles seuls | — | **structurelle** | copies de vues mortes ; gabarits sans vue | à décider après entretiens |
| F20 | Gestion locative (locataires, baux, loyers, quittances) | `md_locative` | cœur d'une agence | 8 modèles à un seul champ de nom | presque tous les modules en dépendent | **structurelle** | aucun écran, aucune propriété (`user`) hors propriétaire | à concevoir si confirmée par les entretiens |
| F21 | États des lieux | `md_etat_lieu` | — | 4 modèles | `md_locative` | **structurelle** | aucun écran | gelé |
| F22 | Syndic et copropriété | `md_syndic` | — | 2 modèles à un nom | `md_GED`, `md_finance`, `md_travaux` | **structurelle** | aucun écran | gelé |
| F23 | Transaction | `md_transaction` | — | rien | — | **vide** | — | gelé |

## 3. Fonctionnalités nécessaires et absentes

| Besoin | Pourquoi | Gravité de l'absence |
|---|---|---|
| Agence, équipe, rôles | un compte égale une personne : une agence de plusieurs personnes ne peut pas partager ses dossiers | HIGH |
| Piste d'audit inaltérable | aucune trace des actions sensibles ni des écritures modifiées ou supprimées | HIGH |
| MOD-00 : échéances, pièces, preuves | cœur de la proposition ; aucun code | HIGH (produit) |
| Import CSV ou Excel | la migration assistée des petites agences est le point d'entrée commercial pressenti | MEDIUM |
| Tâches planifiées, relances | l'alerte d'échéances n'existe qu'à l'affichage | MEDIUM |
| Gestion locative complète | écart principal entre l'outil et le besoin d'une petite agence (DISCOVERY) | MEDIUM, **conditionnel aux entretiens** |

## 4. Constats fonctionnels, avec preuve et suite

| ID | Constat | Preuve | Fichier | Impact | Gravité | Recommandation | Effort | Dépendances |
|---|---|---|---|---|---|---|---|---|
| FN-1 | L'inscription extranet plante et enverrait un mot de passe par e-mail | [V] | `md_extranet/utily/functions.py:7-8`, `md_locative/models.py` | fonctionnalité inutilisable ; si réparée à l'identique : mot de passe en clair par e-mail | HIGH | décision D5 : désactiver, ou jeton d'activation | 2 à 12 h | D5 |
| FN-2 | Menu Travaux : 3 liens vers `inscription_extranet` | [V] | `md_travaux/templates/base_travaux.html:38-52` | navigation trompeuse | MEDIUM | pointer vers les bonnes pages ou retirer | 0,5 h | — |
| FN-3 | Seconde création d'un prêt impossible (échéance n° 1 unique globalement) | [V] `unique=True` | `md_finance/models.py:82` | blocage fonctionnel dès le deuxième prêt | HIGH | `UniqueConstraint(prêt, numéro)` | 1 h | D3 |
| FN-4 | Aucune écriture à double entrée | [R] | `md_cptable/models.py:96-125` | la comptabilité est un carnet de saisie | MEDIUM | noyau d'écritures (cf. 04) | 40 à 60 h | décision métier et réglementaire |
| FN-5 | `md_locative` centrale mais sans écran | [R] | `md_locative/` | tout dépend d'un référentiel vide | MEDIUM | concevoir après entretiens | 60 à 100 h | REQ-DEC-02 |
| FN-6 | `__str__` cassés (admin) | [R] | `md_travaux/models.py:167,502`, `md_locative/models.py:165` | erreurs 500 dans l'administration | LOW | corriger | 0,5 h | — |
| FN-7 | Aucun calcul de prêt malgré `CalculPretForm` | [R] | `md_finance/pages/index.html` | écran trompeur | LOW | calcul ou retrait du formulaire après analyse | 6 h | — |
