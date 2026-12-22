# 12 — TRD (Technical Requirements Document)

Référentiels : ISO/IEC 25010 (maintenabilité), 29148 (traçabilité des exigences), 42010 (description d'architecture). Ancré sur le code réel + diagnostic 22/12.

## 1. Architecture — règles

| ID | Exigence | Statut |
|---|---|---|
| T‑A1 | **Monolithe modulaire Django** ; pas de microservices tant que les frontières ne sont pas stables | EXISTANT (ADR‑0001) |
| T‑A2 | Rendu serveur unifié ; **API `/api/v1`** exposée au premier consommateur avant tout front découplé | PROPOSÉ (ADR‑0002/0015) |
| T‑A3 | Couches par domaine : `services` (cas d'usage, transactions), `selectors` (lectures), `policies`/`permissions` (autorisation), `validators`, `tasks` | PARTIEL → à généraliser |
| T‑A4 | Vues réduites à l'orchestration HTTP ; extraire les vues grasses (`md_cptable` 1021 l., `md_locative` 675 l.) **par caractérisation** (tests avant refactor) | À FIABILISER |
| T‑A5 | Règles d'import inter‑apps explicites ; éviter les dépendances circulaires | PROPOSÉ |
| T‑A6 | Convention de nommage unique (migrer `FICHE_*` MAJUSCULES → PascalCase par étapes) | PROPOSÉ |

## 2. Données & base

| ID | Exigence | Statut |
|---|---|---|
| T‑D1 | PostgreSQL de référence ; recette prouvée (verrous, contraintes, concurrence, `select_for_update` sur ledgers) | À FIABILISER (ADR‑0003) |
| T‑D2 | **Unifier la tenancy** : rattacher à `organisation` les tables globales ; retirer la double source `user`/`organisation` par étapes | PROPOSÉ (D3) |
| T‑D3 | Intégrité en base : conserver et compléter les `CheckConstraint`/`UniqueConstraint` ; unicités **par agence** systématiques | EXISTANT (61/37) → compléter |
| T‑D4 | Index sur clés de filtrage à fort volume (loyers, écritures, documents, `organisation_id`) ; mesurer | PROPOSÉ |
| T‑D5 | Montants en `Decimal`, devises ISO 4217, arrondi explicite ; corriger typages faibles (`duree_pret`, montants `md_travaux`) | À FIABILISER |
| T‑D6 | Migrations réversibles, testées sur copie peuplée ; aucune migration destructive sans sauvegarde + approbation | EXISTANT → maintenir |
| T‑D7 | Immutabilité des journaux (`ModeleImmuable`) ; corrections par extourne/annulation/historisation | EXISTANT |

## 3. Sécurité

| ID | Exigence | Statut |
|---|---|---|
| T‑S1 | Deny‑by‑default ; vérification **serveur** de toutes les permissions (RBAC contextuel + rôles personnalisés ; ABAC là où pertinent) | EXISTANT (ADR‑0005) → auditer la couverture |
| T‑S2 | Isolation tenant sur **chaque** queryset et **chaque** formulaire (restreindre les FK à l'agence) ; tests négatifs | À FIABILISER (tables globales) |
| T‑S3 | Protection IDOR/CSRF/XSS/SSRF/injections ; uploads validés (MIME + antivirus) | PARTIEL (CSRF ok ; MIME/AV à ajouter) |
| T‑S4 | Fichiers **privés** par défaut, URL signées à durée limitée | EXISTANT (GED) → généraliser |
| T‑S5 | Secrets hors dépôt et hors logs ; **rotation** des secrets historiquement exposés | P0 (archive/git) |
| T‑S6 | `FICHE_PAIEMENT_CARTE_BANCAIRE.cle_privee` : chiffrer ou retirer | P0 (D8) |
| T‑S7 | En‑têtes HSTS/CSP/Permissions‑Policy ; cookies Secure/HttpOnly/SameSite ; HTTP→HTTPS fiable (corriger Caddy) | À FIABILISER |
| T‑S8 | Rate limiting à **backend partagé** (Redis) ; aujourd'hui par processus | À FIABILISER |
| T‑S9 | MFA pour accès sensibles ; protection contre l'énumération ; sessions révocables | PARTIEL (sessions ok ; MFA proposé) |
| T‑S10 | Audit immuable (acteur, horodatage, objet, action, résultat, contexte) | EXISTANT (ADR‑0006) |

## 4. API (cible)

| ID | Exigence |
|---|---|
| T‑API1 | `/api/v1` versionnée, OpenAPI généré, conventions REST (ADR‑0004 doc) |
| T‑API2 | Auth : session (interne) + OAuth2/OIDC/scopes (externe) ; webhooks **signés** (déjà pour paiement) |
| T‑API3 | Pagination, filtres par tenant imposés côté serveur, erreurs normalisées |
| T‑API4 | Contrats versionnés + tests d'intégration ; idempotence sur écritures |
| T‑API5 | Cette couche prépare un éventuel front découplé (Vue 3) **sans réécriture** du domaine |

## 5. Performance

| ID | Exigence |
|---|---|
| T‑P1 | `select_related`/`prefetch_related` sur listes et détails (éliminer les N+1, ex. comptage documents GED) |
| T‑P2 | Pagination systématique des listes ; requêtes bornées |
| T‑P3 | Cache partagé (Redis) pour throttle et données chaudes |
| T‑P4 | Budget de requêtes/temps par vue critique, mesuré en test |

## 6. Observabilité & exploitation

| ID | Exigence | Statut |
|---|---|---|
| T‑O1 | Logs **structurés** + correlation ID ; aujourd'hui logging console | À FIABILISER |
| T‑O2 | Métriques + traces (OpenTelemetry) ; sondes `/healthz` `/readyz` `/metrics` | PARTIEL (sondes ok) |
| T‑O3 | Sauvegardes vérifiées + restauration prouvée ; rollback | À FIABILISER |
| T‑O4 | Gestion des erreurs des intégrations externes (dead‑letter, reprise) | PROPOSÉ |
| T‑O5 | Worker de distribution de l'outbox (`EvenementMetier`) + file de tâches | À FIABILISER |

## 7. Tests & CI (cible, d'après le diagnostic)

| Étape CI | Contrôles | Critère de sortie |
|---|---|---|
| Qualité statique | Ruff, typage progressif (mypy/pyright), vérif. imports | 0 bloquant |
| Sécurité dépendances | Bandit, pip‑audit, scan de secrets (Gitleaks) | 0 vulnérabilité critique non acceptée |
| Django | `check`, `makemigrations --check`, `check --deploy` | config valide |
| Base | migrations sur PostgreSQL vierge + mise à niveau | reproductibles |
| Tests | unitaires, intégration, **permissions & cas négatifs**, API | 0 échec non justifié |
| E2E navigateur | Playwright : connexion, création de bail, EDL, quittance, export, portail ; responsive | parcours critiques verts |
| Livraison | build, artefacts, sauvegarde, rollback | déploiement réversible |

**Dette de test à lever (P0)** : suite non verte (7 échecs, état partagé cache/rate‑limit) ; dépendances à l'ordre d'exécution → fixtures isolées, namespace de cache, exécution aléatoire, matrice PostgreSQL.

## 8. Definition of Done & Quality Gates

**DoD d'un incrément** : code + tests ciblés + tests de non‑régression + tests de permissions/négatifs + tests PostgreSQL si contraintes/verrous + E2E si parcours UI + preuve (commit, commande, durée, couverture) + revue indépendante (agent/humain ≠ auteur) + documentation à jour.

**Statuts** (du projet) : `DISCOVERED → ANALYZING → PLANNED → READY → IN_PROGRESS → IMPLEMENTED → TESTING → VERIFIED → DONE`. `IMPLEMENTED ≠ VERIFIED ≠ DONE`. Une tâche ne passe `DONE` que sur **preuve vérifiable** par un tiers.

## 9. Contraintes
- Budget d'hébergement cible ~300 €/mois (décision ouverte ; fournisseur UE type Scalingo envisagé) — à chiffrer.
- Pas de dépendance lourde (framework front, broker) sans **ADR**.
- Respecter les conventions existantes saines ; migrer le legacy **par extraction incrémentale**, jamais par réécriture globale.
