# Performance et capacité (PERF-1)

Méthode : **mesurer, identifier le goulot, formuler une hypothèse, modifier, mesurer, comparer, documenter.** Aucune optimisation sans mesure ; les mesures utiles sont gardées comme tests de non-régression (`tests/test_performance_requetes.py`).

## Ce qui a été mesuré, et comment

Un banc temporaire (non conservé : il générait des données avec les fabriques de tests) a appelé en GET chaque écran sans argument, avec 3 puis 40 lignes par modèle, et compté les requêtes SQL (`CaptureQueriesContext`). Le **nombre de requêtes** est la mesure retenue : les durées sous SQLite local (quelques millisecondes) ne sont pas représentatives de PostgreSQL en production et ne sont donc pas utilisées comme preuve.

## Goulots constatés et corrections

| Écran | Requêtes à 40 lignes, avant | après | Cause | Correction |
|---|---|---|---|---|
| Opérations diverses (`list_ODCpt_comptable`) | 91 | 5 | 2 requêtes par ligne (compte, propriétaire, journal lus un à un) | `select_related` |
| Comptes comptables (`list_cpt_comptable`) | 91 | 5 | 1–2 requêtes par ligne (classe) | `select_related` |
| Classeurs GED (`list_classGD`) | 50 | 7 | un `COUNT` par classeur | `annotate(Count)` |
| Toutes les pages (périmètre d'agence) | 15–18 recherches identiques de l'appartenance sur la seule page d'accueil | 0 recherche séparée | `utilisateurs_du_perimetre` interrogeait `Membre` à chaque appel | le périmètre devient une **sous-requête** de la requête qui l'utilise (aucun cache : pas de périmètre périmé) |
| Accueil | 61 requêtes | voir « Mesure finale » | cumul des appels ci-dessus + indicateurs | — |

Les trois écrans ne dépendent plus du volume (test d'égalité des compteurs à 2 puis 32 lignes). Les droits n'ont pas changé : les tests d'isolation entre agences passent (CI complète).

## PERF-2 — mesure étendue (2026-12-22) : biens, locataires, baux, loyers, comptabilité, accueil

27 routes (listes et détails de `md_locative`, `md_cptable`, `core`/`annonces`), 3 rôles (collaborateur, lecture seule, gérant), 5 puis 40 lignes liées : **aucune ne dépend du volume** (accueil 56 requêtes, listes 9–17, graphe d'un bien 36). Aucun N+1 restant ; le test `PagesLocativesEtComptablesSansN1` (`tests/test_performance_requetes.py`) garde ce résultat.
Index ajouté : `echeance_loyer_impayes` (partiel, `organisation, date_echeance` où `montant_regle < montant`). `EXPLAIN QUERY PLAN` SQLite sur 20 000 échéances : sans lui, la requête « loyers en retard de l'agence » (accueil, relances, indicateurs) parcourt toute la table ; avec lui, recherche par index. Index `(organisation, date_ecriture)` et `(organisation, date_valeur)` **non ajoutés** : le plan ne s'en sert que pour `organisation`, déjà indexée. Preuve PostgreSQL à faire sur la recette (`EXPLAIN (ANALYZE, BUFFERS)`).

## Constats NON corrigés (à décider ou à mesurer en préproduction)

- (Périmé : `core/pagination.py` pagine désormais les listes principales à 50 lignes.) Restent non paginés : `liste_loyers` (échéances d'un bail), `rapprochement_reglements` (toute l'agence, en mémoire), balance du grand livre. `liste_baux` pèse environ 119 ko de HTML à 40 lignes. Tant que les agences ont quelques dizaines de fiches, ce n'est pas un goulot mesuré ; au-delà de quelques centaines de lignes par liste, il le devient. Correction à prévoir avec le tri et les filtres (UI-2).
- **Accueil** : encore 40+ requêtes (indicateurs, urgences, projets). Chaque `COUNT` est indexé par agence ; les regrouper en agrégats est possible mais non démontré nécessaire. Mesuré sur PostgreSQL le 2026-12-02 (jeu de démonstration) : 53 requêtes, p50 62 ms, p95 71 ms ; le volume est trop petit pour décider, à refaire avec plusieurs milliers de fiches.
- **Index** : les clés étrangères sont indexées par Django ; aucun index supplémentaire n'est ajouté sans plan d'exécution (`EXPLAIN`) sur PostgreSQL.
- Le contexte de template des vues est déjà propre à chaque requête (`accounts/utility/request_context.py`) : vérifié, pas de partage entre utilisateurs.

## Évaluation de l'infrastructure (sans sur-construire)

| Brique | État | Décision |
|---|---|---|
| PostgreSQL | utilisé en CI, `CONN_MAX_AGE=60` et `CONN_HEALTH_CHECKS` activés | conservé |
| Fichiers statiques | WhiteNoise | suffisant ; un CDN n'est pas justifié avant un trafic mesuré |
| Redis / cache | absent | **non nécessaire** : aucune lecture coûteuse répétée n'est démontrée après correction des N+1 |
| Celery / workers | absent ; tâches via commandes de gestion (`executer_taches`, `distribuer_evenements`, `detecter_echeances_conformite`) | suffisant ; une file n'est utile que si une tâche dépasse la durée d'une requête, non constaté (aucun OCR ni appel IA en production) |
| Sessions | base de données (défaut Django) | acceptable ; Redis seulement si la table de sessions devient un point chaud |
| Monitoring | `/healthz/` ; journaux (voir `docs/ops/EXPLOITATION_SAAS.md`) | métriques/alertes : voir ce document |

## Architecture cible (déclenchée par des seuils, pas par anticipation)

1. Pagination + tri + filtres sur toutes les listes (seuil : 200 lignes ou 100 ko par page).
2. Agrégats SQL pour l'accueil si sa mesure PostgreSQL dépasse un budget fixé (proposition : 30 requêtes, 200 ms au 95e centile).
3. Cache applicatif Redis uniquement si une lecture identique et coûteuse est mesurée plus de N fois par minute.
4. File de tâches (Celery ou équivalent) uniquement quand une tâche doit survivre à la requête (OCR, export lourd, IA).

## Guide d'exploitation

- Reproduire une mesure : écrire un test qui crée n puis m lignes et compare `len(CaptureQueriesContext)` (modèle : `tests/test_performance_requetes.py`).
- Une régression N+1 fait échouer la CI : corriger avec `select_related` (clé étrangère) ou `prefetch_related` / `annotate` (relation inverse), jamais en masquant par un cache.
- En préproduction : activer `django.db.backends` en `DEBUG` sur une copie, ou `pg_stat_statements`, pour classer les requêtes par temps cumulé avant de toucher au code.
