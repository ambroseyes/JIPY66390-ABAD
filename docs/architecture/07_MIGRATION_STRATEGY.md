# 07 — Stratégie de migration

Date : 24 novembre 2026 · Statut : **PROPOSÉ** · aucun code modifié. Objectif : passer de l'état réel (`docs/audit/`) à l'architecture cible **sans détruire les acquis** et sans jamais perdre de donnée. Calendrier et heures : `docs/ROADMAP.md`.

## 1. Principes

1. **Étranglement progressif** : les nouveaux mécanismes (périmètre, vues génériques, audit) sont introduits à côté de l'existant, puis les modules y sont migrés **un par un**. Les modules déjà migrés et testés (`md_reg`, `md_GED`, accueil) servent de modèle.
2. **Une seule famille de changement par déploiement.**
3. **Expansion → copie → vérification → bascule → nettoyage différé** pour tout changement de schéma ; la contraction (suppression de l'ancien) vient **dans un déploiement ultérieur**.
4. **Toute migration est jouée sur une copie**, avec un rapport chiffré (lignes traitées, conversions impossibles, orphelins) **avant** la production, et avec un **retour arrière joué** lui aussi.
5. **Les tests existants (78) restent verts à chaque étape** ; un test est écrit **avant** chaque correctif.
6. **Aucune porte déclarée franchie** par ce document : elles restent des décisions humaines.

## 2. Séquence

```mermaid
flowchart TB
    P0["Phase 0 : décisions D2, D3, D4 ; rotation des secrets ; droits"]
    P1["Phase 1 : sécurité et isolation complètes"]
    P2["Phase 2 : Organisation, membres, rôles"]
    P3["Phase 3 : piste d'audit"]
    P4["Phase 4 : PostgreSQL, sauvegarde testée, CI"]
    P5["Phase 5 : MOD-00 (conditionnel)"]
    P6["Phase 6 : locatif, travaux, finance (conditionnel)"]
    P7["Phase 7 : automatisation puis IA (conditionnel)"]
    P0 --> P1 --> P2 --> P3 --> P4
    P4 --> P5 --> P6 --> P7
    E["Entretiens terrain : GO"] --> P5
```

| Phase | Ce qui change | Donnée touchée | Garde-fou principal |
|---|---|---|---|
| 1 | filtres de compte, formulaires restreints, suppression par POST, en-têtes, tests génériques | aucune (sauf unicités, étape 1.8) | test d'isolation générique écrit **d'abord** |
| 2 | `core` : `Organisation`, `Membre` ; la propriété passe de `user` à `organisation` | **toutes les tables métier** | reprise automatique 1 compte = 1 organisation ; copie ; colonne ajoutée avant l'ancienne retirée |
| 3 | `AuditEvent` | nouvelle table | écriture seule par service dédié |
| 4 | SQLite → PostgreSQL ; stockage objet ; sauvegarde | **toute la base** | export, import, comparaison des comptages et des sommes ; restauration **jouée** |
| 5 à 7 | nouveaux modules | nouvelles tables | portes G4 à G10, entretiens |

## 3. Détail des migrations de données (cf. `docs/audit/04_DATABASE_AUDIT.md` §3)

| Changement | Méthode | Retour arrière |
|---|---|---|
| Types : SIRET, téléphones, `debit`, `credit`, taux, montants entiers | colonne `*_new` → copie convertie + rapport des lignes non convertibles → comparaison des sommes → bascule du code → suppression **plus tard** | recopie vers l'ancienne colonne tant qu'elle existe |
| Propriété (`user` → `organisation`) | colonne nullable → rattachement par la chaîne de clés → **journal des orphelins** → décision manuelle → `null=False` | l'ancienne clé `user` est conservée jusqu'à la contraction |
| Unicités par compte | requête de détection → renommage ou fusion avec rapport → contrainte → retrait de l'ancienne | retrait de la contrainte |
| `CASCADE` → `PROTECT` | nettoyage des orphelins → changement | inverse |
| Fichiers GED (déplacement) | **copie → vérification de hash → suppression différée** | l'original est conservé jusqu'à vérification |
| Comptabilité | **nouveau noyau** à côté de `OPERATION_DIVERSE` ; anciennes lignes migrées en écritures « à régulariser », **jamais supprimées** | l'ancienne table reste |
| SQLite → PostgreSQL | export du schéma et des données, import sur copie, comparaison table par table ; **après** les conversions de types | retour à SQLite tant que la production n'a pas basculé |

## 4. Compatibilité et coexistence

Pendant la Phase 2, **les deux modèles de propriété coexistent** : le périmètre d'organisation s'applique aux modules migrés ; les autres conservent le filtre `user` (corrigé en Phase 1). Un module n'est basculé que lorsque ses tests d'isolation par organisation passent. Aucune fonctionnalité n'est retirée avant l'analyse de ses usages.

## 5. Gouvernance de la migration

| Élément | Règle |
|---|---|
| Sauvegarde | complète (base et fichiers), **restaurée avec succès** avant tout changement de données |
| Rapport | chaque migration produit un rapport lisible (comptes avant et après, anomalies) joint au ledger |
| Décisions | D3 (données de production) **avant** toute migration de propriété ou de type ; D4 avant la Phase 4 |
| Documentation | `docs/IMPLEMENTATION_STATUS.md` mis à jour à chaque incrément |
| Poussée | locale tant que la rotation des secrets (REQ-DEC-18) et la clarification des droits ne sont pas faites |

## 6. Évolution vers des services autonomes

Un module peut être extrait **sans refonte** s'il respecte quatre conditions, vérifiées par des tests d'architecture : (1) aucune requête directe dans les tables d'un autre module (passage par ses **services**) ; (2) communication par **événements** pour les réactions ; (3) identifiants (UUID) plutôt que clés étrangères croisant les frontières ; (4) permissions vérifiées dans le service. Candidats naturels, **si un besoin mesuré apparaît** : `documents` (extraction et OCR) et `ai` (passerelle). Aucune extraction n'est planifiée : ni microservice, ni file distribuée, tant que la mesure ne la justifie pas.

## 7. Critères de sortie par phase

Les critères (tests, preuves, rapports) sont ceux du plan directeur (`docs/TRANSFORMATION_MASTER_PLAN.md` §6) ; une phase n'est « terminée » qu'avec des **preuves exécutées**, et le franchissement de la porte correspondante reste une décision humaine.
