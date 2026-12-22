# 06 — Structure de la base de données (vue physique)

Base cible : **PostgreSQL** (ADR‑0003), sélection par `database_from_env` ; SQLite encore possible en dev. **CONFIRMÉ PAR LE CODE.** Détail champ‑par‑champ : `05_DICTIONNAIRE_DONNEES.md`.

## 1. Volumétrie du schéma

| Indicateur | Valeur |
|---|---|
| Tables (modèles concrets) | **102** (+ 4 bases abstraites non matérialisées) |
| Clés étrangères | **166** |
| Relations 1‑1 (`OneToOneField`) | **17** |
| Tables d'association (`ManyToManyField`) | **6** (+ tables de jonction implicites) |
| Contraintes d'unicité (`UniqueConstraint`) | **61** |
| Contraintes de validation (`CheckConstraint`) | **37** |
| Index explicites (`models.Index`) | **5** |
| Migrations | **113** |

## 2. Répartition par application

| Application | Modèles | FK | 1‑1 | M2M | Unicités | CHECK | Index | Migrations |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| core | 18 | 19 | 0 | 1 | 9 | 6 | 2 | 16 |
| md_locative | 24 | 32 | 8 | 1 | 18 | 15 | 0 | 17 |
| md_cptable | 10 | 19 | 1 | 0 | 9 | 4 | 0 | 10 |
| md_travaux | 21 | 37 | 0 | 0 | 3 | 1 | 2 | 8 |
| md_etat_lieu | 8 | 14 | 0 | 1 | 3 | 0 | 0 | 3 |
| abonnements | 8 | 11 | 1 | 0 | 3 | 1 | 0 | 5 |
| md_GED | 3 | 11 | 0 | 0 | 2 | 0 | 0 | 7 |
| md_finance | 2 | 10 | 0 | 0 | 3 | 1 | 0 | 7 |
| md_conformite | 2 | 3 | 0 | 0 | 2 | 5 | 1 | 5 |
| accounts | 5 | 0 | 3 | 3 | 0 | 0 | 0 | 7 |
| comptes | 4 | 4 | 2 | 0 | 1 | 0 | 0 | 2 |
| identites | 6 | 2 | 0 | 0 | 2 | 0 | 0 | 1 |
| md_reg | 2 | 3 | 1 | 0 | 1 | 4 | 0 | 6 |
| md_extranet | 1 | 1 | 0 | 0 | 5 | 0 | 0 | 4 |
| profils | 5 | 0 | 1 | 0 | 0 | 0 | 0 | 2 |
| audit | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 12 |
| md_syndic | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |
| annonces / md_transaction | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

## 3. Conventions physiques

- **Clé primaire** : `BigAutoField` implicite (défaut Django 6) sauf `EvenementMetier` et `Tache` qui utilisent un **UUID** (`id = UUIDField`) — adapté à l'outbox et aux tâches distribuées.
- **Colonnes de tenant** : deux familles coexistent —
  - `user_id` (FK `auth_user`) : modèles hérités et récents (double portage) ;
  - `organisation_id` (FK `core_organisation`) via base `RattacheAUneAgence`.
  - Tables **sans colonne de tenant** (globales, à corriger) : `md_locative_fiche_immeuble_locat`, `fiche_contact_locat`, `fiche_fournisseur`, `fiche_location_locat`, `md_syndic_fiche_copropriete`, `fiche_coproprietaire`.
- **Suppression** : majorité en `PROTECT`/`RESTRICT` pour les entités à valeur comptable/juridique ; `CASCADE` pour les enfants purs (lignes, pièces, photos, étapes).
- **Horodatage** : `cree_le`/`modifie_le` (`DateTimeField`) répandus ; journaux immuables datés (`cree_le`, `emis_le`, `acceptee_le`).

## 4. Contraintes notables (extraites du code)

**Unicité par agence (anti‑collision multi‑tenant)** :
`location_nom_unique_par_agence`, `bien_designation_unique_par_agence`, `type_bail_designation_unique_par_agence`, `type_travaux_designation_unique_par_agence`, `role_defini_code_unique_par_organisation`, `tache_une_par_cle_et_agence`, `entree_locataire_cle_unique_par_agence`.

**Unicité par compte (hérité)** :
`*_unique_par_compte` sur comptes comptables, classes, journaux, mandats, classeurs, documents, baux, propriétaires, locataires (e‑mail), prêts, dossiers travaux, extranet.

**Intégrité comptable / financière (CHECK)** :
`ligne_ecriture_*` (débit XOR crédit > 0), `operation_diverse` (débit XOR crédit), `mouvement_loyer_montant_positif`, `periode_comptable_debut_avant_fin`, `ordre_service_montant_positif_ou_nul`, bornes de taux `md_reg` (0–100), `abonnement_statut_*` (statut borné), `reglage_autonomie_*`.

**Idempotence / anti‑rejeu (UNIQUE conditionnels)** :
`paiement_unique_par_fournisseur_et_reference`, `ecriture_numero_unique_par_journal`, `historique_bail` (clé idempotence), `echeance_conformite_une_seule_suivante`, `identites_fournisseur_sujet_unique`, `evenement_compte_cle_unique`, `document_juridique_une_version_par_langue`.

## 5. Index (à renforcer)

Index explicites : `evenement_metier_a_distribuer` (outbox), `tache_a_executer` (file de tâches), `echeance_conformite_user_date`, 2 index `md_travaux`. 

**PROPOSÉ** : ajouter des index sur les clés de filtrage à fort volume — `EcheanceLoyer(bail, date_echeance)`, `MouvementLoyer(echeance, date_valeur)`, `LigneEcriture(compte)`, `FICHE_DOCUMENT(classeur)`, et les colonnes `organisation_id` filtrées sur chaque liste (les listes filtrent systématiquement par tenant). Mesurer avant/après (voir `12_TRD` perf).

## 6. Posture de migration

- **113 migrations** ; historique de schéma significatif. Les assouplissements d'unicité (global → par agence/compte) ont été faits par migrations réversibles testées sur base peuplée (cf. `IMPLEMENTATION_STATUS`), **mais aucune donnée de production n'a été testée** (décision **D3** : existe‑t‑il des données de production à conserver ?).
- **Recette PostgreSQL** à prouver : comportements de verrouillage, contraintes `deferrable`, concurrence, `select_for_update` sur les ledgers (loyers, écritures) — différences possibles avec SQLite.
- **Règle** : toute migration touchant des données passe par copie jetable + aller‑retour‑aller + plan de rollback (ADR‑0007/0003). Aucune migration destructive sans sauvegarde et approbation.

## 7. Risques base de données (synthèse, détail en `16`)

| Risque | Gravité | Action |
|---|---|---|
| Tables globales sans tenant → fuite inter‑agences | **Critique** | rattacher à `organisation`, tests négatifs (D3) |
| `cle_privee` carte bancaire en clair | **Critique** | chiffrer/retirer (D8) |
| Unicités globales résiduelles (SIRET, fax, tél dans `accounts`) | Élevé | revoir la portée (agence vs global) |
| Index insuffisants sur volumes (loyers, écritures) | Moyen | ajouter + mesurer |
| Typage faible hérité (`duree_pret`, montants `md_travaux`) | Moyen | migrer vers types corrects |
| Recette PostgreSQL non prouvée | Élevé | matrice de tests PostgreSQL + concurrence |
