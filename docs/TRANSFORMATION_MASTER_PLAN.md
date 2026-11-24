# TRANSFORMATION_MASTER_PLAN — plan directeur de JIPY66390-ABAD

Date : 24 novembre 2026 · Statut : **PROPOSÉ, à approuver** (« pas de refonte globale sans audit et plan approuvé »). Première mission : analyse seule, aucun code modifié.
Documents liés : `ARCHITECTURE_AS_IS.md` · `FEATURE_INVENTORY.md` · `SECURITY_AUDIT.md` · `TECHNICAL_DEBT.md` · `ARCHITECTURE_TO_BE.md` · `ROADMAP.md` · `IMPLEMENTATION_STATUS.md` · `DECISION_LOG.md` · `TEST_STRATEGY.md`.

## 1. Ce qu'est le projet aujourd'hui, en dix lignes

1. Une application Django 6.1.3 de ≈ 5 800 lignes applicatives (≈ 8 100 avec migrations et tests), 12 applications, rendu côté serveur, SQLite. [V]
2. **Deux modules sont solides et testés** : GED et mandats ; avec l'accueil et la charte, ce sont les 78 tests, qui passent. [V]
3. Quatre applications (`md_locative`, `md_etat_lieu`, `md_syndic`, `md_transaction`) n'ont **aucun écran** ; `md_locative`, centrale, n'a que des modèles. [V]
4. `md_travaux`, `md_cptable`, `md_finance`, `md_extranet` ont des écrans, mais **sans tests** et avec les **trous de sécurité les plus sérieux** : accès par identifiant sans filtre (extranet), clés étrangères d'autres comptes acceptées par les formulaires, 11 suppressions par GET.
5. Il n'y a **ni agence, ni équipe, ni rôle** : un compte égale une personne.
6. Il n'y a **ni CI, ni conteneur, ni sauvegarde, ni journalisation, ni piste d'audit**.
7. Le cœur de la proposition (MOD-00 : échéances, pièces, preuves) **n'existe pas**.
8. Aucune donnée n'existe pour une IA.
9. Les secrets passés restent dans l'historique ; leur rotation est une action humaine non faite.
10. Le dépôt est sain sur le plan des principes (isolation des listes, CSRF, fichiers privés), ce qui en fait une **bonne base**, à condition de fermer d'abord les trous ci-dessus.

## 2. Le cadre qui s'impose (CLAUDE.md et décisions)

| Contrainte | Conséquence sur le plan |
|---|---|
| Après G0, **seule la phase Fondations** est autorisée : agence, équipe et rôles ; isolation complète des modules ; hébergement, sauvegarde, CI ; piste d'audit | les phases 1 à 4 couvrent exactement cela ; le reste est conditionnel |
| Gel de MOD-05 et MOD-07 ; **MOD-00 minimal d'abord** ; moteur de données différé | ni transaction, ni saisonnier, ni IA avant les entretiens et un GO |
| 8 à 10 entretiens avant tout engagement commercial (REQ-DEC-22) | les phases 5 à 7 attendent le terrain |
| Aucun code partagé ni démonstration avant rotation des secrets et clarification des droits | toutes les branches restent locales |
| **6 h par semaine, 300 € par mois** (REQ-DEC-23) | feuille de route chiffrée en heures ; Fondations ≈ 4 à 5 mois |
| Aucune règle réglementaire codée de mémoire, moteur fail-closed | MOD-00 attend `REGULATORY_MATRIX.md` validée par un juriste |
| Un incrément vérifié à la fois, tests d'abord, rien de poussé sans accord | méthode de chaque ligne de la feuille de route |

## 3. Vision cible, en phases

| Phase | Objectif | Porte | Heures |
|---|---|---|---|
| **1** | Fermer les trous de sécurité et d'isolation ; rendre `pytest`-équivalent fiable (tests génériques) | G3 | 42 à 54 |
| **2** | Introduire l'**Organisation** et les rôles ; périmètre automatique des données | G3 | 30 à 40 |
| **3** | **Piste d'audit** en ajout seul | G3 | 10 à 14 |
| **4** | PostgreSQL, conteneur, sauvegarde testée, intégration continue | G3, G10 (préparation) | 23 à 25 |
| 5 | **MOD-00 minimal** : échéances, pièces, preuves (sous conditions) | G4, G7 | 40 à 60 |
| 6 | Gestion locative, migration des modules restants (sous conditions) | G9 | 60 à 100 |
| 7 | Automatisation puis assistance IA explicable (sous conditions) | G7 | à définir |

Détail des incréments, critères d'acceptation et dépendances : `ROADMAP.md`.

## 4. Règles d'exécution de chaque incrément

1. Objectif, fichiers concernés, dépendances, critères d'acceptation **écrits avant** de coder.
2. **Test rouge, puis correctif, puis test vert** ; vérification des régressions sur les 78 tests existants.
3. Vérification de sécurité : isolation, CSRF, fichiers, échappement.
4. Migration réversible, jouée depuis une base vide **et** depuis une copie de données.
5. Documentation et ledger mis à jour (`IMPLEMENTATION_STATUS.md`) ; commit local ; poussée seulement sur accord explicite.
6. Aucune fonctionnalité supprimée sans analyse de ses usages et dépendances.
7. Pas de passage à une phase dépendante tant que les fondations critiques de la précédente ne sont pas **validées par une preuve exécutée**.

## 5. Risques principaux

| Risque | Gravité | Parade |
|---|---|---|
| Fuite entre comptes par identifiant ou clé étrangère forgés (S1, S2) | élevée | Phase 1 en tête ; tests génériques d'abord |
| Migration de la propriété sur des données de production inconnues | élevée | décision D3 avant R1.8 et R2.1 ; copie et réversibilité |
| Secrets de l'historique non révoqués | élevée | action humaine P0.1, avant toute poussée |
| Droits sur le code non établis | élevée | action humaine P0.2 |
| Ambition plus grande que la capacité (6 h par semaine) | moyenne | calendrier chiffré ; phases conditionnelles |
| Dépendance centrale sur `md_locative`, sans écran | moyenne | n'engager le locatif qu'après les entretiens |
| Avancer sans retour terrain | moyenne | porte des entretiens avant les phases 5 à 7 |

## 6. Critères de réussite des Fondations

La fin de la Phase 4 est atteinte quand, preuves exécutées à l'appui : (a) un test générique prouve qu'aucun compte ni aucune organisation ne peut lire, modifier ou supprimer l'objet d'une autre ; (b) aucune action destructive ne passe par GET ; (c) les données sont rattachées à une organisation avec des rôles ; (d) toute action sensible est journalisée de façon inaltérable ; (e) l'application tourne sur une base de production avec une sauvegarde **restaurée avec succès** ; (f) la CI exécute tests, contrôles et migrations ; (g) la couverture est **mesurée**. La déclaration de ces portes reste une décision humaine.

## 7. Décisions à obtenir avant d'aller plus loin

D1 à D9 de `DECISION_LOG.md`. **Aucun incrément ne démarre avant votre approbation de ce plan.** La Phase 1 (R1.0 à R1.6) n'a besoin d'aucune autre décision.
