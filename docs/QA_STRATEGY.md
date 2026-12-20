# QA_STRATEGY — stratégie qualité et tests de JIPY66390-ABAD

Date : 1er décembre 2026. Remplace `TEST_STRATEGY.md` (24 novembre, 78 tests, périmée). Chaque chiffre vient d'une exécution de ce jour ; ce qui n'a pas été exécuté est dit.
Preuves : **[V]** exécuté le 2026-12-01 · **[R]** relevé par lecture du code · **[NON MESURÉ]** non exécuté.

## 1. État mesuré

| Mesure | Résultat | Preuve |
|---|---|---|
| Tests | **1 595**, OK, 16 ignorés (SQLite). Les 16 ignorés sont propres à PostgreSQL ou aux outils `pg_dump`/`psql` : ils tournent dans le job `tests-postgresql` de la CI, **non exécutés ici** | [V] `sh scripts/ci.sh`, 138 s |
| Couverture (lignes et branches) | **96 %** : 5 982 instructions, 188 non couvertes, 950 branches, 52 partielles | [V] `coverage report` |
| `ruff` (nommage, sécurité, exceptions larges, logique) | propre | [V] étape 1/6 de la CI |
| Migrations | aucune modification de modèle sans migration dans nos applications ; migrations rejouées depuis une base vide | [V] étapes 3 et 4 |
| `check --deploy` en production | aucun avertissement | [V] étape 5 |
| Vulnérabilités des dépendances d'exécution | `pip-audit -r requirements.txt` dans la CI ; **non lancé ici** (réseau) | [R] `.github/workflows/ci.yml` |
| Typage statique (mypy, pyright) | **absent** | [R] |
| Tests de bout en bout dans un navigateur | **absents** | [R] |
| Tests de charge | **absents** | [R] |

Le 96 % est une **ligne de base**, pas une preuve de qualité : il dit quelles lignes ont été exécutées, pas que les règles métier sont vérifiées. La qualité des tests écrits depuis D1 est établie autrement : tests écrits avant le code (rouges avant, verts après) et **sabotages** (une mutation volontaire du code que le test doit attraper) consignés dans les messages de commit.

## 2. Outils : évalués, décisions

| Outil | Décision | Raison |
|---|---|---|
| Lanceur Django (`manage.py test`) | **conserver** | 1 595 tests, un lanceur maison (`src/test_runner.py`) qui isole les fichiers créés. Migrer vers pytest-django réécrirait des milliers de lignes de fixtures pour un gain que rien ne demande aujourd'hui |
| pytest, pytest-django | **différé** | À reconsidérer pour les **nouveaux** tests seulement si la paramétrisation devient un besoin réel. Les deux lanceurs peuvent cohabiter |
| factory_boy | **non adopté** | `tests/factories.py` (`make`) couvre le besoin. Un remplacement n'apporte rien tant que les fabriques actuelles ne gênent pas |
| coverage | **adopté (QA-1)** | Branches comprises, seuil dans `pyproject.toml`, rapports XML et HTML conservés par la CI |
| ruff | en place | Jeux de règles de `scripts/ci.sh` |
| Typage | **proposé, non fait** | Commencer par `django-stubs` et `mypy` sur les modules **nouveaux** (`core/autorisation.py`, `core/catalogue.py`, `core/lecture_valeurs.py`), en avertissement d'abord. Ne pas typer l'existant d'un seul coup |
| E2E navigateur | **proposé, non fait** | Playwright sur 3 parcours (connexion → fiche → suppression par le gérant ; invitation d'un membre ; relance de loyer validée). Demande un serveur de test et un navigateur dans la CI : à décider |

## 3. Seuil de couverture

`fail_under = 94` dans `pyproject.toml`, **un seul endroit**. Mesure du jour : 96 %. Marge de 2 points pour les tests propres à PostgreSQL. Règle : on **relève** le seuil quand la ligne de base monte, on ne le baisse jamais sans décision écrite. Un test du contrat CI (`tests/test_ci_contract.py`) impose : seuil présent et ≥ 90, mesure des branches, exclusions limitées aux migrations et aux `tests.py` vides, mêmes applications que la porte de lint.

Preuve que la porte mord : la CI relancée avec un seuil inatteignable (99,9) sort en erreur (code 2), **et** produit quand même `coverage.xml` et `html/` ([V]).

## 4. Matrice de risques

Gravité = conséquence d'une défaillance non détectée. « Couverture par les tests » = fichiers qui vérifient la **règle**, pas seulement l'existence d'une route. « Écart » = ce qui reste non vérifié, mesuré ou relevé.

| Risque | Gravité | Couverture par les tests | Écart connu |
|---|---|---|---|
| Fuite de données entre agences (tenant) | critique | `test_scope_organisation*.py` (3 fichiers), `test_data_isolation`, `test_balayage_inter_comptes` (toute route à identifiant, compte tiers et visiteur), `test_forged_references`, `test_media_isolation`, `test_extranet_isolation`, `test_permissions_iam` | `/admin/` n'est pas soumis au périmètre ni aux rôles (limite connue, `IMPLEMENTATION_STATUS.md`) ; unicités en base encore par compte ; aucun test **multi-agences par utilisateur** (le cas n'existe pas encore : IAM-3) |
| Élévation de privilèges (rôles, suppression) | critique | `test_roles`, `test_permissions_iam`, `test_members`, `test_invitations`, `test_destructive_get`, `test_accounting_deletions` | `donnees.lire` n'est pas exigée par le contrôle central |
| Authentification et sessions | critique | `test_login_throttle`, `test_public_signup`, `test_creer_gerant`, `test_csrf`, `test_production_settings`, `test_pages_acces` | compteur de tentatives **local au processus** (plusieurs workers : cache partagé requis) ; pas de test de fermeture de session à la désactivation (IAM-6) |
| Exactitude des montants et des taux | critique | `test_montants_operations`, `test_taux_et_montants`, `test_loan_amounts`, `test_entry_validation`, `test_loans_screen`, `test_rents`, `test_receipts` | migrations D1/D2 jamais jouées sur une **base réelle** (aucune n'existe) ; hypothèses métier (taux en %, zéro permis) à confirmer |
| Perte d'historique comptable | élevée | `test_accounting_deletions`, `test_cascade_listing` | D5 (archivage) non commencée : une suppression en cascade reste possible |
| Documents (confidentialité, intégrité) | élevée | `test_ged`, `test_documents_b3`, `test_media_isolation`, `test_dossier_preuve*`, `test_rattacher_documents` | chemin de stockage fondé sur l'identifiant de l'auteur |
| Workflows (échéances, relances, conformité) | élevée | `test_conformite*`, `test_relances_proposees`, `test_reminders`, `test_moteur_*` | la preuve de concurrence réelle (`test_conformite_concurrence`) ne tourne que sur PostgreSQL : **non exécutée ici** |
| Contrats (baux, mandats) | élevée | `test_leases`, `test_mandats` | aucune règle juridique validée par un juriste (matrice de conformité en brouillon) |
| Ordres de service et devis (travaux) | moyenne | `test_travaux_sinistre`, `test_forged_references`, D2 (`montant_os`) | **`md_travaux/views.py` : 66 %** : les écrans *demande de devis* (création, modification, suppression) et une partie de la modification d'un dossier ne sont exécutés par aucun test (lignes 86-94, 134-227) |
| Sauvegarde et restauration | élevée | `test_backup_restore` (32 tests), `test_scalingo` | exercice de restauration réelle : outils PostgreSQL requis, **non exécuté ici** |
| Configuration de production | élevée | `test_production_settings`, `test_database_settings`, `test_ci_contract` (`check --deploy`) | `src/dburl.py` 19 % et `src/settings.py` 61 % **dans la mesure locale** : ces chemins tournent surtout dans des sous-processus et dans le job PostgreSQL, que `coverage` ne voit pas ici |
| Régression d'interface et d'accessibilité | moyenne | `test_design_tokens`, `test_contraste_pages_acces`, `test_pages_smoke`, `test_error_pages` | aucun test dans un vrai navigateur |
| API | — | **sans objet : aucune API publiée** (ADR-0002, rendu serveur) | à créer avec IAM-7, `peut` côté serveur |

## 5. Liste des tests critiques

Un test est **critique** si son échec signifie une fuite de données, une élévation de privilèges, un montant faux ou une perte de données. Ils doivent rester verts avant tout fusion ; aucun ne peut être ignoré (`skip`) sans décision écrite, hors les 16 propres à PostgreSQL, qui tournent dans la CI.

1. **Isolation entre agences** : `test_scope_organisation.py`, `test_scope_organisation_comptabilite.py`, `test_scope_organisation_travaux_extranet.py`, `test_balayage_inter_comptes.py`, `test_data_isolation.py`, `test_forged_references.py`, `test_media_isolation.py`, `test_extranet_isolation.py`.
2. **Droits** : `test_permissions_iam.py` (refus par défaut, rôle absent, autre agence), `test_roles.py`, `test_members.py`, `test_invitations.py`.
3. **Suppressions** : `test_destructive_get.py` (aucune suppression en GET, garde structurel), `test_accounting_deletions.py`, `test_cascade_listing.py`.
4. **Authentification** : `test_login_throttle.py`, `test_csrf.py`, `test_public_signup.py`, `test_production_settings.py`.
5. **Données financières** : `test_montants_operations.py`, `test_taux_et_montants.py`, `test_loan_amounts.py`, `test_rents.py`, `test_receipts.py`.
6. **Piste d'audit** : `test_audit.py`, `test_matrice_audit.py`.
7. **Contrat CI** : `test_ci_contract.py` (seuil de couverture, migrations, lint, privilège minimal).

## 6. Règles

1. Tout bogue corrigé reçoit d'abord un test qui échoue pour la bonne raison, puis la correction.
2. Une fonctionnalité critique ne se fusionne pas sans test de sa **règle** : un test qui vérifie seulement qu'une route répond 200 ne compte pas.
3. Un test réussi n'est cité que s'il a été exécuté ; ce qui n'a pas tourné (PostgreSQL, restauration réelle, navigateur) est écrit comme tel.
4. Le seuil de couverture ne baisse pas.
5. Aucune donnée personnelle réelle dans les tests ; aucun fichier écrit dans le dépôt (`src/test_runner.py`).

## 7. Pipeline

`.github/workflows/ci.yml`, trois jobs, droits en lecture seule, aucun secret :

| Job | Fait |
|---|---|
| `tests` | installe `requirements.txt` et `requirements-dev.txt`, lance `scripts/ci.sh` : lint (6 étapes : ruff, `check`, migrations manquantes, migrations depuis une base vide et collecte statique, `check --deploy`, tests mesurés avec seuil) ; conserve `reports/` 14 jours même en cas d'échec |
| `tests-postgresql` | la même chose sur PostgreSQL 16 (concurrence réelle, restauration, déclencheurs d'audit) |
| `dependencies` | `pip-audit -r requirements.txt` (dépendances d'exécution) |

**Blocage des déploiements : non en place.** Le dépôt n'a pas de workflow de déploiement ; `Procfile` lance `migrate` après déploiement sur la plateforme. Pour qu'un échec critique bloque réellement, il faut une **règle de protection de la branche `master`** exigeant les trois jobs avant fusion, et un déploiement déclenché seulement depuis `master`. C'est un réglage du dépôt GitHub (partagé) : **non appliqué**, à décider.

## 8. Plan par incrément

| # | Incrément | Statut |
|---|---|---|
| QA-1 | mesure de couverture, seuil mesuré, rapports en CI, cette stratégie, matrice de risques, liste des tests critiques | **TESTED** (`tests/test_ci_contract.py` : 7 tests ajoutés, rouges avant) |
| QA-2 | combler `md_travaux/views.py` : modification de dossier (6 tests, `tests/test_travaux_dossier_modification.py`) | **TESTED** |
| QA-3 | protection de `master` : exiger les trois jobs | NOT_STARTED, **décision requise** |
| QA-4 | `pip-audit` aussi sur `requirements-dev.txt` ; job `typage` (mypy, `continue-on-error`) sur 4 modules | **TESTED** (contrat du workflow) ; **NOT VERIFIED** : la CI distante ne démarre pas (D-GOV-5), mypy non exécuté ici, non épinglé |
| QA-5 | E2E Playwright sur trois parcours | NOT_STARTED, **décision requise** (navigateur en CI) |
| QA-6 | `ci.sh` conserve `coverage.data` ; job `couverture-fusionnee` (`coverage combine` des deux artefacts, seuil appliqué au total) | **TESTED** (contrat) ; **NOT VERIFIED** (jamais exécuté, D-GOV-5) |
