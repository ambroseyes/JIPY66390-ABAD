# 07 — Évaluation de la stratégie de test

Date : 2026-12-22. Branche `livraison/v2-premium`, HEAD `5cc835f`. Évaluation en **lecture seule** : aucun fichier de code ni de test modifié, **suite complète non lancée** (3 837 tests annoncés verts sur SQLite par la mission). Seule exécution : un sous-ensemble de 5 modules (voir §2), base SQLite de test jetable, fichier de couverture dans le dossier temporaire de session.
Preuves : **[L]** lecture du code · **[AST]** comptage par analyse syntaxique · **[M]** mesure exécutée aujourd'hui · **[DOC]** affirmé par un document du dépôt, non revérifié · **HYPOTHÈSE** non prouvé.

## 0. Synthèse

Le dépôt est mieux outillé que la moyenne : lanceur maison qui isole les fichiers, couverture avec branches et seuil, balayage automatique d'isolation inter-agences, job PostgreSQL en CI, contrat de CI testé. Les écarts sont ailleurs : **le cache de limitation de débit est partagé entre modules** (TEST-01), **PostgreSQL et la vraie concurrence ne sont jamais exercés ici** (TEST-02), **aucun E2E navigateur automatisé** (TEST-03), et **les chiffres de qualité publiés sont périmés** (TEST-04 : 1 588 tests mesurés à 96 %, la suite en compte maintenant 3 837).

## 1. Inventaire par catégorie

Tous les tests sont dans un seul dossier plat `tests/` (237 fichiers `test_*.py` + `factories.py`, `support_*.py`, `juridique.py`, etc.) ; les `tests.py` des applications sont vides (exclus de la couverture). Aucun sous-dossier, aucun marqueur/étiquette : **on ne peut pas lancer une catégorie** (TEST-10).

Comptage **[AST]** : 3 645 méthodes `test*` dans 238 fichiers (3 837 annoncés à l'exécution : l'écart de 192 vient des tests hérités d'une classe de base, des sous-tests et des tests générés ; non rapproché fichier par fichier).

Répartition **par nom de fichier** (heuristique, un fichier = une catégorie, donc approximative) :

| Catégorie | Tests ≈ | Fichiers significatifs |
|---|---|---|
| Métier / intégration (vues + BD, `TestCase`) | 2 313 | `test_pilote_*`, `test_leases`, `test_reglements_journal`, `test_grand_livre`, `test_conformite*`, `test_ged`… |
| Permissions et isolation | 370 | `test_scope_organisation*`, `test_balayage_inter_comptes`, `test_data_isolation`, `test_forged_references`, `test_permissions_iam`, `test_roles*`, `test_extranet_isolation`, `test_media_isolation` |
| Interface statique (responsive, a11y/contrastes, thème, gabarits) | 282 | `test_responsive_p2`, `test_charte_contrastes`, `test_mobile`, `test_design_tokens`, `test_mode_sombre`, `test_modale` |
| Sécurité (authentification, limitation, CSRF, sessions) | 264 | `test_login_throttle`, `test_p1_limitation`, `test_csrf`, `test_production_settings`, `test_identites_*`, `test_inscription_*` |
| Base de données (migrations, unicité, audit, sauvegarde) | 182 | `test_migration_*`, `test_audit`, `test_backup_restore`, `test_per_account_uniqueness` |
| Non-régression / pannes | 160 | `test_independent_review_fixes`, `test_second_review_fixes`, `test_pannes_*`, `test_panne_toutes_routes`, `test_error_*` |
| Concurrence | 54 (dont 19 réellement concurrents, PostgreSQL seul) | voir TEST-02 |
| Performance (requêtes, pagination) | 20 | `test_performance_requetes` (nombre de requêtes, pas de temps) |
| E2E navigateur | **0** | — |
| Unitaires purs (`SimpleTestCase`) | non dénombrés | HYPOTHÈSE : minoritaires ; la quasi-totalité passe par la base |

**E2E / navigateur** **[L]** : `playwright>=1.66.1` est dans le groupe `dev` de `pyproject.toml` mais **pas** dans `requirements-dev.txt` (installé par la CI) ; il est pourtant importable dans `.venv` **[M]** et un Chromium est dans `~/Library/Caches/ms-playwright/chromium-1260`. Il n'y a ni `package.json` racine, ni `conftest.py`, ni fichier `*.spec.*`. Ce qui existe = **scripts de mesure manuels** dans `docs/ux/verification/` (`mesure_responsive.py`, `mesure_mobile.py`, `rendu_pages.py`, `navigateurs/axe.js`, `clavier.js`, `performance.js`) : jamais lancés par la suite ni par la CI, résultats consignés en Markdown (`L9_MESURES.md`, `docs/design-system/10_TESTS_VISUELS.md`, qui le dit : « aucun test de ce dossier n'est automatisé »). Exécutable ici : **probable** (module + navigateur présents), **non essayé**.

## 2. Couverture

- Configuration **présente** **[L]** : `pyproject.toml` `[tool.coverage.run]` (branches, 20 applications + `src`, omit migrations et `tests.py`), `fail_under = 94`, rapports XML/HTML/`coverage.data` conservés par `scripts/ci.sh` étape 6/6, job CI `couverture-fusionnee` (SQLite + PostgreSQL). Pas de `.coveragerc`, pas de pytest/pytest-cov (décision documentée dans `docs/QA_STRATEGY.md` §2).
- Ligne de base publiée : **96 %**, mesurée le 2026-12-01 sur **1 588–1 595 tests** **[DOC]**. Aujourd'hui 3 837 tests : **la couverture globale actuelle n'est pas connue** (non mesurée, par consigne).
- **Mesure PARTIELLE, non représentative du total** **[M]** : 5 modules de test (`test_siret`, `test_login_throttle`, `test_p1_limitation`, `test_roles`, `test_permissions_iam` : 57 tests OK en 14 s). Sur trois fichiers de code qu'ils visent : `accounts/utility/login_throttle.py` 94 % (manque 46-47), `identites/limitation.py` 92 % (39-41), `core/autorisation.py` 78 % (23, 31, 37, 39-40) ; total de ces trois fichiers 88 %. Le total « toutes applications » de cette exécution (44 %) n'a aucun sens : 5 modules sur 238.

## 3. Constats

### TEST-01 — Cache de limitation de débit partagé entre modules — Gravité HAUTE — **CONFIRMÉ** (cause) / **À VÉRIFIER** (reproduction)
- Preuve **[L]** : `CACHES` = `LocMemCache` unique (`src/cacheurl.py`, sans `DJANGO_REDIS_URL`) ; `identites/limitation.py` (`LIMITE_ENTREE=20`, `LIMITE_RETOUR=30`, `LIMITE_TRANSFERT=5`, fenêtre 5 min) et `accounts/utility/login_throttle.py` (`MAX_FAILURES=5`, 15 min) comptent **par adresse** dans ce cache. Le client de test utilise toujours `127.0.0.1` : tous les modules cumulent sur la même clé pendant 5 minutes, dans le même processus. Rien ne vide le cache entre classes.
- Seuls **16 modules sur 238** appellent `cache.clear()` / `caches[...]` (31 occurrences). `test_siret.py` le fait déjà dans `setUp` avec le commentaire « le limiteur d'inscription compte par adresse dans un cache partagé entre modules » : l'état de `HEAD` contient donc déjà un correctif local, pas général. Neuf modules qui frappent des routes d'identités/inscription ne vident rien : `test_extranet_isolation`, `test_extranet_signup_disabled`, `test_identites_liaison`, `test_migration_extranet`, `test_migration_travaux`, `test_p1_fournisseurs`, `test_p1_type_compte`, `test_profils_sections`, `test_scope_organisation_travaux_extranet`.
- Risque : verts ou rouges selon l'ordre et la durée de la suite ; sur une machine plus rapide la fenêtre de 5 min cumule davantage ; masque de vraies régressions derrière des 429.
- **Correction proposée** (générale, un seul endroit, sans toucher aux 238 fichiers) : dans `src/test_runner.py`, faire fournir par `IsolatedFilesRunner` une classe de résultat dont `startTest` exécute `for c in django.core.cache.caches.all(): c.clear()`. Variante : classe de base `tests/base.py` avec `setUp` vidant le cache (demande de migrer chaque module). Ne **pas** désactiver le cache par `DummyCache` globalement : `test_p1_limitation` et `test_login_throttle` ont besoin d'un cache réel. Option complémentaire : régler `REMOTE_ADDR` distinct par test (plus lourd).
- **Test de clôture** : (a) test d'isolation « sentinelle » : deux `TestCase` dans le même module, le premier écrit `cache.set("sentinelle", 1)`, le second doit lire `None` ; (b) exécuter `manage.py test tests.test_error_handlers tests.test_siret tests.test_acceptation_juridique` dans cet ordre, puis `--reverse`, sans 429 ; (c) retirer le `cache.clear()` de `test_siret.setUp` : doit rester vert.

### TEST-02 — PostgreSQL et la concurrence réelle non exercés ici — Gravité HAUTE — **CONFIRMÉ** (absence locale) / **À VÉRIFIER** (exécution en CI)
- Preuve **[L]** : `.github/workflows/ci.yml` définit le job `tests-postgresql` (service `postgres:16`, `scripts/ci.sh` identique) ; `scripts/ci.sh` retire `DJANGO_DATABASE_URL` sauf `CI_ALLOW_DATABASE_URL=true`. Mais `docs/QA_STRATEGY.md` écrit que « la CI distante ne démarre pas (D-GOV-5) » **[DOC]** : aucune trace d'une exécution PostgreSQL réussie de la suite actuelle. Les tests PostgreSQL sont **ignorés** sur SQLite : 
  - concurrence réelle (threads + deux connexions) : `test_changement_formule` (1), `test_comptes_garanties` (1), `test_comptes_organisation` (3), `test_concurrence_agence` (2), `test_conformite_concurrence` (4 + 8) = **19 tests** ; `test_reglements_journal` : 1 (`skipTest`, paiements parallèles) ;
  - déclencheurs d'audit : `test_audit` `test_postgresql_also_refuses_truncate` (1) ;
  - restauration réelle : `test_backup_restore` `RestoreDrillTests` + `DrillUnreachableServerTests` (outils `pg_dump`/`psql`) ; un `skipTest` si outils clients plus anciens que le serveur ;
  - `select_for_update` : `test_conformite` (1), `test_matrice_conformite` (1) (`skipUnlessDBFeature('has_select_for_update')`, faux sur SQLite : les verrous de ligne ne sont donc **pas prouvés** localement).
- Autres ignorés conditionnels : 4 tests `ChecksumTests` (ne s'ignorent que si root), `test_media_isolation` (idem), `test_modale` (si `node` absent ; `node` v20 présent ici donc exécuté). Total relevé par lecture ≈ 24–25 ; la mission en compte 24 : concorde à un test près, **le décompte exact n'a pas été rapproché de la sortie du lanceur** (HYPOTHÈSE : un des tests d'outils `pg_*` tourne ou non selon la machine).
- Aucun test n'utilise `pytest-django`/`--reuse-db` ; aucun réglage de test PostgreSQL dédié (`DJANGO_DATABASE_URL` en variable d'environnement, `test_database_settings` vérifie l'analyse de l'adresse seulement).
- **Correction proposée** : (1) obtenir une exécution PostgreSQL verte de la suite complète (poste local avec `postgres:16` éphémère, ou CI) et en archiver la sortie ; (2) rendre le job `tests-postgresql` bloquant (protection de branche, QA-3) ; (3) une exécution planifiée (cron hebdomadaire) pour détecter les dérives ; (4) corriger les `skipTest` internes en `skipUnless` pour qu'ils soient comptés comme ignorés par le lanceur (et non silencieusement verts).
- **Test de clôture** : sortie de `manage.py test tests` sous PostgreSQL avec 0 échec et le nombre d'ignorés ≤ 3 (cas root/outils) ; les 19 tests de concurrence y sont exécutés (vérifier `connection.vendor == 'postgresql'` dans le journal).

### TEST-03 — Aucun E2E navigateur automatisé — Gravité MOYENNE-HAUTE — **DÉCISION ATTENDUE** (QA-5)
- Preuve **[L]** : §1. Playwright et Chromium sont disponibles localement, mais aucun test ne les pilote ; `docs/livraison/RECETTE.md` déclare le rendu visuel « NON PROUVÉ » et `docs/design-system/12_RAPPORT_FINAL.md` : 10 captures vues sur 80. Responsive, accessibilité, tiroir/modale/impression ne sont couverts que par des **tests de gabarit** (chaînes, jetons, CSS) : ils ne détectent ni un débordement réel, ni un focus clavier cassé.
- **Correction proposée** : 3 parcours Playwright sous `tests_e2e/` (hors `tests/` pour ne pas ralentir la suite) : connexion → fiche → suppression par le gérant ; invitation d'un membre ; relance de loyer validée ; plus un test axe-core (déjà `docs/ux/verification/navigateurs/axe.js`) sur 5 pages clés et une vérification de non-débordement à 320/390/768 px. Serveur `runserver` sur SQLite jetable, job CI séparé non bloquant au début. Épingler Playwright dans `requirements-dev.txt` (aujourd'hui seulement dans `pyproject.toml`) et auditer par `pip-audit`.
- **Test de clôture** : job CI `e2e` vert avec traces/captures en artefact ; un défaut volontaire (bouton masqué, débordement à 320 px) le fait échouer.

### TEST-04 — Chiffres de qualité périmés ; couverture globale actuelle inconnue — Gravité MOYENNE — **CONFIRMÉ**
- Preuve **[DOC]** : `docs/QA_STRATEGY.md` (1er décembre) : 1 595 tests, 96 %, 138 s, 16 ignorés ; `pyproject.toml` : « 1 588 tests ». Actuel : 3 837 tests, ≈ 11 minutes, 24 ignorés. La CI a `timeout-minutes: 15` pour `tests` (le job exécute lint + migrations + suite mesurée par `coverage`, ≈ 1,3–1,5 fois plus lent) : **marge probablement insuffisante** (HYPOTHÈSE : 11 min sans mesure → > 14 min avec coverage et branches) ; `tests-postgresql` : 20 min.
- **Correction** : remesurer la couverture complète une fois (hors de cette mission), mettre à jour `QA_STRATEGY.md` et le seuil (le relever si la base monte) ; relever les `timeout-minutes` ; mesurer la durée par module pour isoler les plus lents (`manage.py test --timing`).
- **Test de clôture** : `coverage report` complet archivé avec date et nombre de tests ; `tests/test_ci_contract.py` étendu pour exiger que le nombre de tests cité dans `pyproject.toml` ne dépasse pas d'un facteur 1,5 le nombre réel (ou retirer le chiffre du commentaire).

### TEST-05 — Dépendance à l'horloge réelle et dates codées en dur — Gravité MOYENNE — **HYPOTHÈSE** (bombes à retardement) / **CONFIRMÉ** (usage)
- Preuve **[L]** : 56 appels à `date.today()`/`timezone.now()`/`datetime.now()` dans 37 fichiers, 10 fichiers seulement figent ou patchent le temps ; **aucune bibliothèque de gel du temps** (`freezegun` absent) ; 82 dates `date(2025|2026|2027, …)` codées. Un test qui compare une date codée à « aujourd'hui » basculera à une date inconnue ; les tests de limitation de débit et de verrouillage de connexion dépendent de la fenêtre réelle.
- **Correction** : fonction/horloge injectable (`core` fournit-il déjà `aujourd_hui` ? à vérifier) ou `mock.patch("django.utils.timezone.now")` via un utilitaire `tests/support_temps.py` ; exécuter la suite avec la date système avancée de 13 mois (`faketime`) en tâche planifiée.
- **Test de clôture** : suite verte avec l'horloge à 2027-12-22 et à 2028-02-29.

### TEST-06 — États globaux et fichiers résiduels — Gravité MOYENNE-BASSE — **CONFIRMÉ** (cas) / **À VÉRIFIER** (origine)
- `tests/test_scalingo.py:16` : `os.environ["MOTO_S3_CUSTOM_ENDPOINTS"] = …` à l'**import**, jamais restauré : fuit dans tous les tests suivants du même processus **[L]**.
- 10 modules appellent `tempfile.mkdtemp` à l'import (`test_audit`, `test_balayage_inter_comptes`, `test_data_isolation`, `test_demo_platform`, `test_demo_walkthrough`, `test_documents_b3`, `test_ged`, `test_graine_referentiels_par_agence`, `test_home`, `test_leases`, `test_mandats`, `test_scope_organisation`…) : atténué car `IsolatedFilesRunner` redirige `tempfile.tempdir` avant l'import et supprime le dossier à la fin **[L]**.
- `media/` et `private_media/` du dépôt contiennent **358 fichiers** (ignorés par Git sauf un), datés du 2026-11-24 au 2026-12-07 et 2 du 2026-12-21 **[M]**. Origine non attribuée (tests antérieurs au lanceur, démo ou usage manuel) : **À VÉRIFIER** par comparaison avant/après d'une exécution ; ils font courir le risque de tests qui supposent un dossier vide.
- Tests supposant une base vide : **non évalué exhaustivement** (HYPOTHÈSE : les `TestCase` sont isolés par transaction ; les `TransactionTestCase` (15 fichiers) vident les tables et pourraient faire disparaître des données de migration/référentiels pour les tests suivants ; `test_reprise_sur_base_peuplee` existe pour le cas inverse).
- **Correction** : `addCleanup(os.environ.pop, …)`/`mock.patch.dict` dans `test_scalingo` ; test de garde dans `test_media_isolation` : le dépôt `media/` et `private_media/` ne change pas (somme des tailles/noms) pendant la suite ; `serialized_rollback = True` sur les `TransactionTestCase` qui en ont besoin.
- **Test de clôture** : instantané de `media/` et `private_media/` identique avant/après la suite ; `os.environ` identique avant/après.

### TEST-07 — Qualité : assertions et structure — Gravité MOYENNE-BASSE — **VÉRIFIÉ** (échantillon)
- **[AST]** 68 méthodes sans appel `assert*` apparent. Échantillon lu : 3 sur 4 s'appuient sur un **assistant d'assertion** (`self.badge(...)`, `self.refuse(...)`) : faux positifs (`test_badges_etat`, `test_identites_jeton`) ; 1 réelle : `test_abonnements.QuotasTests.test_without_subscription_nothing_is_limited` (« passe si aucune exception » : assertion implicite, à renforcer avec `assertIsNone` ou un compteur). Les 64 autres : **non lus**.
- Tautologies détectables (`assertTrue(True)`, `assertEqual(x, x)`) : **0**.
- Noms : descriptifs (comportement attendu en anglais ou français), cohérents avec `rules/common/testing.md`. Structure AAA : respectée de façon informelle (Arrange via `make(...)`/`setUp`), non vérifiée mécaniquement.
- Ordre de grandeur : fichiers volumineux au-dessus du plafond de 800 lignes : **non mesuré**.
- **Correction** : script de garde (`tests/test_qualite_tests.py`) qui échoue sur toute méthode `test*` sans `assert*`, `assertRaises`, `subTest` ou appel d'assistant déclaré dans une liste blanche motivée ; mutation testing (`mutmut`) sur `core/autorisation.py`, `core/scope.py`, `identites/limitation.py` en preuve que les tests mordent (les commits citent déjà des « sabotages » manuels **[DOC]**).
- **Test de clôture** : la garde passe ; une assertion supprimée volontairement la fait échouer.

### TEST-08 — Permissions et isolation inter-agences : couverture à lacunes précises — Gravité MOYENNE — **VÉRIFIÉ** (périmètre) / **À VÉRIFIER** (matrice par rôle)
- Couvert **[L][M]** : `tests/test_balayage_inter_comptes.py` énumère par `get_resolver()` **308 routes à paramètres** (jouées par un autre compte et par un visiteur, en GET et POST, avec détecteur de fuite, de fichier servi, d'écriture et d'e-mail) et **219 routes sans paramètre** (GET par un autre compte, détection des marqueurs d'Alice), avec témoin positif. Une route ajoutée est couverte automatiquement.
- **Lacunes** : (1) **3 routes à expression régulière ignorées** par l'énumération (compteur `ignorees`) ; (2) `admin/`, `logout`, `deconnexion` exclus ; (3) **POST sur les routes sans paramètre** (créations, imports, recherche) par un autre compte : non joués (seul le GET) ; (4) une exposition **acceptée** : `XXL-IMMO/md_cptable/od-comptable/ajouter` (catalogue de modules, D-IAM-8) ; (5) le balayage ne teste pas les **rôles** (lecture seule, collaborateur) route par route : les droits par rôle sont testés sur des vues choisies (`test_permissions_iam`, `test_roles`, `test_droit_ecriture`, `test_members`), pas sur toutes ; (6) `docs/QA_STRATEGY.md` note : `donnees.lire` non exigée par le contrôle central ; `/admin/` hors périmètre/rôles ; pas de test « utilisateur membre de plusieurs agences » complet (`test_agences_multiples`, `test_agence_active` existent : à relire).
- **Correction** : étendre le balayage : POST sur les routes sans paramètre ; un second balayage « rôle lecture seule » qui exige 403/302 sur toute route en écriture ; faire échouer si `ignorees > 0` sans liste motivée.
- **Test de clôture** : le balayage échoue quand on retire volontairement le filtre d'agence d'une vue de création, et quand on enlève le contrôle de rôle d'une vue d'écriture.

### TEST-09 — Ordre d'exécution jamais éprouvé — Gravité BASSE — **CONFIRMÉ**
- Preuve **[L]** : `scripts/ci.sh` et le lanceur n'emploient ni `--shuffle`, ni `--reverse`, ni `--parallel` ; l'indépendance n'est donc vérifiée que dans un ordre (alphabétique par module, `TestCase` avant `TransactionTestCase`). `--parallel` ne serait de toute façon pas compatible avec le lanceur maison tel quel (dossier temporaire unique) : **non évalué**.
- **Correction** : tâche planifiée `manage.py test tests --shuffle --reverse` et `--shuffle=<graine>` (Django ≥ 4.2 ; ce dépôt est en Django 6.1), graine affichée en cas d'échec.
- **Test de clôture** : 3 graines différentes vertes.

### TEST-10 — Catégories non sélectionnables, pas de test de performance ni de charge — Gravité BASSE — **CONFIRMÉ**
- Pas de `@tag(...)` Django ; `test_performance_requetes` compte les requêtes (20 tests de volume/pagination), aucun test de temps de réponse, aucun test de charge (`QA_STRATEGY` : « absents »). 
- **Correction** : `@tag("e2e","pg","lent")` sur les classes concernées ; `manage.py test --tag`/`--exclude-tag` ; mesures de temps hors suite (`docs/ux/verification/mesure_performance.py` existe).

### TEST-11 — Garde-fous CI non appliqués — Gravité MOYENNE — **DÉCISION ATTENDUE** (QA-3) / **BLOQUÉ** (exécution distante)
- Preuve **[L]** : `ci.yml` : jobs `tests`, `dependencies` (`pip-audit`), `tests-postgresql`, `typage` (`continue-on-error: true`, mypy sur 4 modules, non épinglé), `couverture-fusionnee` (`if: always()`, jamais exécuté **[DOC]**). Étapes de `ci.sh` : ruff (`N,S,BLE,E722,B,F` ; `tests/` avec un jeu réduit), `check`, `makemigrations --check`, migrations depuis une base vide + `collectstatic`, `check --deploy --fail-level WARNING`, suite sous `coverage`. **Absent** : protection de branche (non appliquée **[DOC]**), E2E, exécution planifiée, ordre aléatoire, test de migration sur base peuplée.
- `ci.sh` étape 4 « migrations depuis une base vide » n'exerce pas les migrations sur des **données** (`docs/QA_STRATEGY.md` : « jamais jouées sur une base réelle »).
- **Test de clôture** : une exécution distante verte des cinq jobs, et la protection de branche exigeant `tests`, `tests-postgresql`, `dependencies`.

## 4. Correctif général proposé pour l'indépendance (TEST-01, 05, 06)

1. `src/test_runner.py` : résultat de test dont `startTest` vide tous les caches Django ; `setup_test_environment` sauvegarde et restaure `os.environ`.
2. `tests/support_temps.py` : horloge figée réutilisable ; interdire `date.today()` direct dans les nouveaux tests par une règle ruff ou un test de garde.
3. Garde de non-pollution du dépôt (`media/`, `private_media/`, `reports/`).
4. Tâche planifiée : `--shuffle`, `--reverse`, horloge avancée.
Chaque point est un changement de code **non réalisé** ici (mission en lecture seule).

## 5. Stratégie cible par couche

| Couche | Aujourd'hui | Cible |
|---|---|---|
| Unitaire (`SimpleTestCase`, fonctions pures : taux, montants, machine d'états) | minoritaire | marquer et exécuter en tête de CI (< 1 min) |
| Intégration (vues + BD) | cœur de la suite | conserver ; fabrique `tests/factories.py` ; remise à zéro du cache par test |
| Base de données | SQLite par défaut ; PostgreSQL en CI non confirmé | PostgreSQL comme base de **référence** (SQLite pour le développement rapide), `--shuffle` hebdomadaire |
| Permissions/isolation | balayage automatique + tests par rôle | balayage étendu (POST, rôle lecture seule), `ignorees == 0` |
| Sécurité | limitation, CSRF, sessions, jetons | idem + test d'isolation du cache ; `bandit` ou règles `S` de ruff déjà actives |
| Concurrence | 19 tests, PostgreSQL seul | exécutés et prouvés verts sur PostgreSQL, bloquants |
| Non-régression | fichiers `*_review_fixes`, `pannes_*` | un test rouge d'abord par bogue (règle déjà écrite) ; mutation testing ciblé |
| E2E | 0 | 3 parcours Playwright + axe sur 5 pages |
| Responsive/a11y | tests de gabarit + mesures manuelles | mesure de débordement et axe automatisées en E2E |
| Performance | comptage de requêtes | idem + budget de temps sur 5 écrans en E2E ; charge : hors périmètre tant qu'aucune exigence chiffrée |
| CI | 5 jobs dont 1 informatif | protection de branche, exécution distante vérifiée, nocturne planifiée |

## 6. Ce qui n'a pas été fait

- La suite complète n'a pas été lancée ; aucun chiffre ici n'en provient. Les 24 ignorés et la durée de 11 min sont ceux de la mission.
- Pas d'exécution PostgreSQL, pas d'E2E, pas de reproduction du 429 (cause établie par lecture).
- L'échantillon d'assertions (4 sur 68) et la lecture du balayage sont partiels.
