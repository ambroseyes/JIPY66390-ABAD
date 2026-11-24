# ARCHITECTURE_TO_BE — architecture cible de JIPY66390-ABAD

> **Synthèse de la première mission.** Le détail (technologies évaluées, modules, modèle de domaine, sécurité, API, événements, AI Gateway, migration, ADR) est dans `docs/architecture/` ; en cas d'écart, **le détail prévaut**.

Date : 24 novembre 2026. **PROPOSÉ** : rien de ce document n'est réalisé ni décidé. Les points qui demandent une décision humaine sont renvoyés à `DECISION_LOG.md`.
Fondements : `ARCHITECTURE_AS_IS.md` (état réel), `SECURITY_AUDIT.md`, et le cadre du projet (CLAUDE.md : Django seule base, monolithe modulaire, un incrément vérifié à la fois).

## 1. Principes

1. **Monolithe modulaire Django.** Pas de microservices : un seul déploiement, des frontières nettes entre applications. Une extraction ne se justifie que par un besoin mesuré, pas par la mode.
2. **Conserver ce qui est testé** : `md_reg`, `md_GED`, l'accueil et la charte servent de modèle. Migration module par module (« étrangler » l'ancien), sans jamais affaiblir une garantie déjà testée.
3. **Les règles métier au même endroit** : une couche `services` par domaine ; les vues restent fines ; les formulaires ne portent que la validation de saisie.
4. **L'isolation n'est pas une convention, c'est un mécanisme** : un seul moyen d'obtenir des objets d'un compte, impossible à oublier, vérifié par un test générique.
5. **Rien de simulé** : une fonctionnalité non opérationnelle n'a ni bouton ni lien.

## 2. Vue d'ensemble

```
Navigateur  →  Django (rendu serveur, un seul shell base_app.html)
                 │
   ┌─────────────┴──────────────────────────────────────────────┐
   │ core  : Organisation · Membre(rôle) · AuditEvent · périmètre │   ← Phases 2 et 3
   ├──────────────────────────────────────────────────────────────┤
   │ conformité (MOD-00) : règles datées · échéances · preuves    │   ← Phase 5 (sous conditions)
   ├──────────────────────────────────────────────────────────────┤
   │ GED · mandats · accueil   (existants, migrés, testés)        │
   │ gestion locative · travaux · extranet · compta (à migrer)    │   ← Phases 1 et 6
   └──────────────────────────────────────────────────────────────┘
        PostgreSQL (UE) · stockage privé des fichiers · sauvegardes testées · CI   ← Phase 4
```

## 3. Composants cibles

### 3.1 `core` — organisation, rôles, périmètre (Fondations)
- `Organisation` (l'agence ou le cabinet) et `Membre(utilisateur, organisation, rôle)`. Rôles proposés : **gérant, collaborateur, lecture seule** (REQ-DEC-08, jamais validé).
- Propriété : remplacer la clé étrangère `user` par `organisation` (le `user` devient `créé_par`). **Reprise automatique** : un compte existant devient une organisation à un membre gérant ; aucune donnée perdue. Conditionnée à la décision D3 (existe-t-il des données de production ?).
- **Mécanisme de périmètre** : un modèle abstrait `OwnedByOrganisation` et un `QuerySet` qui n'expose que `pour(request)` ; des vues génériques (liste, détail, création, modification, **suppression par confirmation puis POST**) et un `ScopedModelForm` qui restreint automatiquement toute clé étrangère à l'organisation. Les copies de CRUD actuelles (D1) disparaissent au fur et à mesure.
- Unicités **par organisation**, jamais globales.

### 3.2 Piste d'audit (Fondations)
- `AuditEvent` **en ajout seul** : acteur, organisation, action, objet, horodatage, résumé avant et après. Écriture uniquement par un service dédié, jamais de modification ni de suppression ; chaînage de hachage pour la détection d'altération (PROPOSÉ, à décider).
- Journalise les actions sensibles : connexion, changement de rôle, suppression, téléchargement de document, export.

### 3.3 Conformité et preuve — MOD-00 (priorité produit, **sous conditions**)
- Échéances, pièces et preuves ; règles **datées et sourcées**, jamais codées de mémoire : elles viennent de `REGULATORY_MATRIX.md` **validée par un juriste** (REQ-DEC-05 et REQ-DEC-20 encore ouverts).
- Moteur **fail-closed** : en cas de doute, il ne conclut pas à la conformité.
- Dossier de preuve exportable, s'appuyant sur la GED existante.
- Ce composant est de la logique **déterministe et explicable** ; ce n'est pas de l'IA.

### 3.4 Gestion locative (si confirmée par les entretiens)
`md_locative` n'a aujourd'hui que des modèles. Elle est reprise sur le mécanisme de périmètre, avec les écrans de locataires, baux, loyers et quittances, **seulement** si REQ-DEC-02 est confirmé par le terrain.

### 3.5 Automatisation
Commandes de gestion planifiées (échéances, relances, rappels) lancées par le planificateur du système, sans file de tâches distribuée tant que le volume ne l'exige pas. Après MOD-00.

### 3.6 Intelligence artificielle (**différée**)
Hors de la fondation. Conditions préalables : données propres, une organisation par compte, isolation prouvée, piste d'audit. Forme visée : **recommandations explicables** soumises à validation humaine, jamais d'action autonome sur une donnée ; aucune donnée personnelle réelle ; fournisseur et lieu de traitement choisis selon le RGPD (UE). Le projet ne contient aujourd'hui **aucune donnée à apprendre** (invariant stratégique).

### 3.7 Exploitation
PostgreSQL en UE ; fichiers privés ; sauvegarde **avec restauration testée** ; intégration continue (tests, `check`, migrations depuis une base vide) ; journalisation ; configuration entièrement par l'environnement (base, e-mail). Le coût doit tenir dans 300 €/mois (REQ-DEC-23) : chiffrage à faire avec la décision D4.

## 4. Multi-organisation et multi-agence

L'`Organisation` de 3.1 donne **plusieurs agences isolées dans un même déploiement**, sans microservice. Un niveau « agence » à l'intérieur d'une organisation (plusieurs sites) n'est **pas prévu** : il se superposerait plus tard sans refonte. La cible validée reste celle des administrateurs de biens indépendants et petits cabinets (REQ-DEC-21).

## 5. Ce qui est volontairement exclu

Microservices et files de messages ; refonte du rendu en application monopage ; réécriture des modules qui marchent ; renommage des modèles `FICHE_*` ; développement des modules gelés (transaction, saisonnier) ; IA avant la fondation.

## 6. Risques de la trajectoire

| Risque | Parade |
|---|---|
| Migration de la propriété (`user` → `organisation`) sur des données existantes | décision D3 ; migration réversible testée depuis une copie ; une seule étape de contraction après vérification |
| Régression d'une garantie testée | test d'isolation générique écrit **avant** de toucher aux modules |
| Dérive de périmètre (« bout en bout », IA) | portes G3 à G10 ; phases conditionnelles du plan directeur |
| Capacité (6 h par semaine) | feuille de route chiffrée en heures ; un incrément à la fois |
