# 09 — Feuille de route maîtresse P0 à P4

Date : 22/12/2026 · Branche `livraison/v2-premium` · dépôt lu à `3affcc0` · suite complète du 22/12/2026 sur `4695b5d` : 3 853 tests, OK, 24 ignorés, **SQLite, pas PostgreSQL** · serveur de recette 192.168.88.148 : code `574497b`, correctifs plus tardifs non déployés (`docs/livraison/AVANCEMENT.md`).

Statuts : CONFIRMÉ, VÉRIFIÉ, À VÉRIFIER, BLOQUÉ, REPORTÉ, DÉCISION ATTENDUE. Les identifiants SEC/DB/UX/TEST/ARCH/MOD renvoient à `04`, `05`, `06`, `07`, `08_TECHNICAL_DEBT_REGISTER.md` ; `ARCH-Dnn` à `02_ARCHITECTURE_TO_BE.md` ; `CH-nn` à `MASTER_PROGRESS.md`.

## 0. Résumé

| Phase | Objet | Avancement | État réel |
|---|---|---|---|
| **P0** | Stabilisation | **33,3 % démontré (8 tâches sur 24)** après le déploiement du 22/12/2026 ; aucune correction locale en attente | EN COURS, partiel (§2) |
| **P1** | Cœur métier | **0 %**, non démarrée | des composants préexistants existent (grand livre, règlements), mais aucune tâche P1 n'a été entreprise comme telle |
| **P2** | GED, OCR, conformité | **0 %**, non démarrée | OCR bloqué (moteur absent) ; matrice réglementaire bloquée |
| **P3** | Automatisation et intégrations | **0 %**, non démarrée | intégrations externes bloquées (identifiants, fournisseur de paiement) |
| **P4** | IA | **0 %**, non démarrée | cadre IA non signé ; aucune donnée à apprendre |

**Les phases P1 à P4 ne sont pas démarrées.** Leur contenu ci-dessous est une proposition de séquencement faite à partir des dettes recensées, non un état d'avancement. **Les modules syndic et transaction ne sont développés qu'après validation de leur périmètre** (ARCH-D04, D-L3-06, D-L3-07).

Règle de passage d'une phase à la suivante : pas de phase dépendante tant que les fondations critiques de la précédente ne sont pas validées par une preuve exécutée (`docs/TRANSFORMATION_MASTER_PLAN.md` §4 règle 7). Cela s'applique : P1 (écritures comptables, concurrence) suppose P0 PostgreSQL.

## 1. Règle de calcul de l'avancement de P0

- Une **tâche** est une unité vérifiable : un état observable et une preuve citée (commit, test nommé, mesure, document). Les 24 tâches ci-dessous se déduisent de la liste de P0 du mandat : nettoyage des artefacts du dépôt, secrets exposés, configuration, tests instables, réconciliation des documents techniques, HTTPS, en-têtes de sécurité, PostgreSQL, isolation inter-agences, parcours E2E critiques. Chaque rubrique est subdivisée en tâches dont la clôture est écrite dans les audits (`04` à `07`).
- **FAIT** exige : une preuve citée **et** le critère de clôture de la tâche atteint, ou, à défaut, une réserve écrite sur la part non atteinte. Une réserve qui empêche la clôture classe la tâche ailleurs que FAIT.
- **FAIT EN LOCAL** : corrigé dans le dépôt avec un test nommé et une suite verte, **non déployé** sur la 148.
- **NON FAIT** : tout le reste, y compris « analysé » et « planifié ».
- Pondération : **aucune**. Chaque tâche compte 1. Le pourcentage est un rapport de comptage, non d'effort : une tâche de rotation de secrets pèse autant qu'une tâche d'en-tête.
- Le total (24) n'est pas figé par l'audit : un constat nouveau ajoute des tâches. Un pourcentage qui baisse est possible et honnête.

## 2. P0 — Stabilisation

### 2.1 Tableau des tâches (nombre fait / nombre total)

| N° | Rubrique | Tâche vérifiable | État | Preuve citée | Réserve ou ce qui manque |
|---|---|---|---|---|---|
| P0-01 | Artefacts du dépôt | Fichiers non suivis à la racine (PDF, PNG, ZIP, `.claude/`) triés : suivis, déplacés ou ignorés | NON FAIT | `git status --short` du 22/12/2026 : `?? .claude/`, PNG et PDF à la racine ; `01` en-tête | Décision humaine sur ce qui se garde (certains sont des références de conception, `XXL-Lockimmo_Mission_Claude_Code_V2.md` §2) |
| P0-02 | Artefacts du dépôt | `media/` et `private_media/` : 358 fichiers résiduels attribués, test de garde de non-pollution | NON FAIT | `07` TEST-06 (origine « À VÉRIFIER ») | Aucun test de garde ; origine non attribuée |
| P0-03 | Secrets exposés | Secrets de l'historique Git renouvelés (`docs/ops/ROTATION_SECRETS.md`) | NON FAIT | D-GOV-1 : « action de l'administrateur : non faite » ; `docs/TRANSFORMATION_MASTER_PLAN.md` §5 | Action humaine ; aucune vérification possible depuis le dépôt |
| P0-04 | Secrets exposés | Fichiers `.env` imbriqués exclus du contexte de build Docker | FAIT (déployé le 22/12/2026, `8d04ef7` ; `.env` absent de l'image reconstruite, vérifié par `ls` dans le conteneur) | `eb82226` ; `tests/test_container_files.py::test_an_environment_file_in_a_subfolder_stays_out_of_the_build_context` ; suite 3 853 OK sur `4695b5d` | Non déployé ; le test lit `.dockerignore`, il ne construit pas d'image (test de clôture `04` non exécuté) ; rotation des secrets d'une image déjà partagée non établie |
| P0-05 | Configuration | `LOGIN_URL` défini (UX-02) | FAIT (déployé le 22/12/2026 ; page protégée sans session → 302 vers `/XXL-IMMO?next=…`, mesuré sur la 148) | `fad63cf` ; `tests/test_reacceptation_cgu.py` (2 tests) | Non déployé : le lien 404 vu sur la 148 reste en ligne |
| P0-06 | Configuration | Réglages de production : durée de session (SEC-10), Redis et proxy TLS obligatoires hors DEBUG (SEC-07), mode démo/inscription publique du serveur (SEC-15), `/admin/` restreint (SEC-13) | NON FAIT | `04` SEC-07, 10, 13, 15 | SEC-15 : DÉCISION ATTENDUE (serveur : données fictives uniquement ?) |
| P0-07 | Tests instables | Isolation du cache entre tests (TEST-01) | FAIT | `28c5501`, `4a0292b` ; `tests/test_isolation_cache.py` (7 tests) ; suite 3 853 OK ; antécédent : `4446f45` avait 7 échecs (6 `test_siret`, 1 `test_feuilles_de_style`) dont 6 de cause TEST-01 (`docs/livraison/RAPPORT_INTERVENTION_2026-12-22.md` §3) | Changement de code de test, rien à déployer. Tests de clôture (b) et (c) de `07` non rejoués. Les échecs de `test_feuilles_de_style` (copies d'agents) relevaient d'une autre cause |
| P0-08 | Tests instables | Horloge réelle et dates codées (TEST-05), états globaux et fichiers résiduels (TEST-06), ordre jamais éprouvé (TEST-09) | NON FAIT | `07` TEST-05, 06, 09 | Aucun garde-fou ; `--shuffle`/`--reverse` jamais lancés |
| P0-09 | Documents techniques | Réconciliation : `docs/ARCHITECTURE_AS_IS.md`, `ARCHITECTURE_REFERENCE.md`, `FEATURE_INVENTORY.md`, `IMPLEMENTATION_STATUS.md`, `DATA_QUALITY.md`, D-L3-06, `docs/QA_STRATEGY.md` alignés sur le code ; `04`, `06`, `07` mis à jour après les correctifs du 22/12 | NON FAIT | `01` §6 (14 écarts), DB-14, TEST-04 | L'écart est **mesuré** (`01` §6, `05` DB-14) ; la correction n'est pas faite. Les documents `01` à `09` sont des diagnostics et un pilotage, non une réconciliation des anciens |
| P0-10 | HTTPS | Redirection HTTP → HTTPS sur le proxy de recette | FAIT | `1a079fc` (`Caddyfile`, `http_redirect`) ; `docs/livraison/RECETTE.md` « Recette du 22/12/2026 » : 308 vers `https://` ; `docs/livraison/AVANCEMENT.md` : VÉRIFIÉ côté serveur | À VÉRIFIER sur un téléphone réel (bogue du `.txt`) ; contrôle par requêtes HTTP seulement, aucun navigateur |
| P0-11 | HTTPS | Certificat reconnu par les appareils (autorité interne installée ou certificat public) | NON FAIT | `RAPPORT_INTERVENTION` §5 : certificat auto-signé, anomalie « majeure » | Action humaine : installer l'autorité interne sur les appareils |
| P0-12 | En-têtes | HSTS actif (SEC-04, `security.W004`) | NON FAIT | `04` SEC-04 ; `DJANGO_HSTS_SECONDS: "0"` dans `deploy/local/docker-compose.yml:61` | Durée à décider (ARCH-D08) |
| P0-13 | En-têtes | `Content-Security-Policy` (d'abord Report-Only) et `Permissions-Policy` (SEC-04, UX-18) | FAIT (déployé le 22/12/2026, `curl -sI` : `Permissions-Policy` et `Content-Security-Policy-Report-Only` présents) : `2d9650f`, `tests/test_en_tetes_securite.py` ; CSP en rapport seul uniquement | `04` SEC-04 ; `06` UX-18 | Inventaire des scripts et styles en ligne préalable (UX-13) |
| P0-14 | En-têtes | `Cache-Control: no-store, private` sur les pages authentifiées (SEC-05) | FAIT (déployé le 22/12/2026, `curl -sI` : `Cache-Control: no-store, private`) : `2d9650f`, `tests/test_en_tetes_securite.py` | `04` SEC-05 | — |
| P0-15 | PostgreSQL | Moteur PostgreSQL en service sur la recette | FAIT | `RAPPORT_INTERVENTION` §1 ligne 2 (sauvegarde de base avant déploiement), `docs/livraison/AVANCEMENT.md` (services `app`, `db`, `cache`, base sauvegardée) ; `05` DB-13 (`pg_dump`) ; `04` SEC-01 (mots de passe PostgreSQL du compose) | Preuve **indirecte** (documents, non une requête de version faite dans cette mission) ; version non relevée |
| P0-16 | PostgreSQL | Suite complète exécutée sur PostgreSQL 16, sortie archivée, ignorés ≤ 3 (TEST-02) | NON FAIT | `docs/livraison/AVANCEMENT.md` : « Tests PostgreSQL : À VÉRIFIER » ; `07` TEST-02 | 19 tests de concurrence réelle jamais exécutés |
| P0-17 | PostgreSQL | Migrations depuis une base vide sous PostgreSQL ; `makemigrations --check --dry-run` sans argument code 0 (DB-12, DB-04) | NON FAIT | `05` DB-04 (code 1 vérifié), DB-12 | Monkeypatch `auth.User` non traité |
| P0-18 | PostgreSQL | Sauvegarde planifiée et chiffrée, restauration rejouée sur PostgreSQL 16 (DB-13) | NON FAIT | `05` DB-13 ; `docs/ops/SAUVEGARDE.md` | Outillage présent, exploitation absente ; exercice antérieur à l'état actuel (73 tables) |
| P0-19 | Isolation inter-agences | Balayage automatique des routes (308 routes à paramètres + 219 sans) vert | FAIT | `tests/test_balayage_inter_comptes.py` (`07` TEST-08) ; suite 3 853 OK sur `4695b5d` ; `04` §3 (121 accès par identifiant relus, aucun IDOR exploitable hors SEC-12) | **SQLite seulement** ; isolation **non testée sur le serveur** (`RAPPORT_INTERVENTION` §4 « Non testé ») ; lacunes en P0-20 |
| P0-20 | Isolation inter-agences | Lacunes du balayage fermées : POST sur routes sans paramètre, passe « lecture seule », `ignorees == 0` (TEST-08) | NON FAIT | `07` TEST-08 | — |
| P0-21 | Isolation inter-agences | Fiche prestataire résolue dans le périmètre de l'agence (SEC-12) | NON FAIT | `04` SEC-12 | DÉCISION ATTENDUE (annuaire global ou propre à l'agence) |
| P0-22 | E2E | Parcours 1 : connexion → fiche → suppression par le gérant, sous navigateur automatisé | NON FAIT | `07` TEST-03 : 0 test E2E | DÉCISION ATTENDUE (QA-5) |
| P0-23 | E2E | Parcours 2 : invitation d'un membre | NON FAIT | `07` TEST-03 | idem |
| P0-24 | E2E | Parcours 3 : relance de loyer validée | NON FAIT | `07` TEST-03 | idem |

### 2.2 Calcul

| Catégorie | Nombre | Tâches |
|---|---|---|
| FAIT | **8** | P0-04, P0-05, P0-07, P0-10, P0-13, P0-14, P0-15, P0-19 |
| FAIT EN LOCAL (non déployé) | **0** | — |
| NON FAIT | **16** | P0-01, 02, 03, 06, 08, 09, 11, 12, 16, 17, 18, 20, 21, 22, 23, 24 |
| **Total** | **24** | |

- Avancement démontré (FAIT / total) : 8 / 24 = **33,3 %** (après le déploiement du 22/12/2026 ; avant : 4 / 24 = 16,7 %).
- Corrections locales non déployées : aucune (tout ce qui était local au 22/12 a été poussé et déployé sur `8d04ef7`). P0-13 n'est fait qu'en mode rapport seul ; HSTS (P0-12) reste non fait.
- Même en acceptant que les quatre FAIT soient tous solides, **trois sur quatre portent une réserve** (P0-10 : téléphone non essayé ; P0-15 : preuve indirecte ; P0-19 : SQLite seulement, pas de test sur le serveur) ; P0-07 est le seul FAIT sans réserve de fond, parce qu'il ne touche que du code de test.
- Si P0-15 et P0-19 étaient requalifiés « partiel » faute de mesure directe, le chiffre démontré tomberait à 2 / 24 = 8,3 %. Ce choix de classement est celui du rédacteur ; il est écrit pour être contesté.
- P0 n'est **pas terminée** et ne peut l'être sans actions humaines : P0-01, P0-03, P0-06 (partiel), P0-11, P0-21, P0-22 à P0-24 (décision QA-5).

### 2.3 Dépendances et critères d'acceptation de P0

| Tâches | Dépendances | Critère d'acceptation (source) |
|---|---|---|
| P0-03, P0-04 | action de l'administrateur du dépôt | `docker build` puis `docker run --rm IMAGE sh -c 'test ! -e /app/deploy/local/.env'` (`04` SEC-01) ; secrets de l'historique renouvelés (D-GOV-1) |
| P0-06, P0-12 à P0-14 | décision durée HSTS ; déploiement sur la 148 | `check --deploy` sans W004 ; contrôle externe `curl -sI` des quatre en-têtes sur un hôte autorisé (`04` SEC-04) ; test d'en-tête `no-store` sur 3 pages authentifiées (SEC-05) |
| P0-16 à P0-18 | PostgreSQL 16 éphémère local ou CI distante (D-GOV-5 bloque la CI) | sortie de `manage.py test tests` sous PostgreSQL : 0 échec, ignorés ≤ 3 (`07` TEST-02) ; restauration chronométrée sous le RTO (`05` DB-13) |
| P0-08, P0-20 | P0-16 (le balayage et l'ordre aléatoire sont à rejouer sous PostgreSQL) | trois graines `--shuffle` vertes (TEST-09) ; balayage qui échoue si l'on retire un filtre d'agence (TEST-08) |
| P0-22 à P0-24 | décision QA-5 ; Playwright épinglé dans `requirements-dev.txt` | job E2E vert avec traces ; défaut volontaire qui le fait échouer (`07` TEST-03) |
| P0-09 | aucune | un test compare les chiffres cités (modèles, contraintes) à l'introspection (`05` DB-14) |

## 3. P1 — Cœur métier (non démarrée, 0 %)

**État réel** : aucune tâche n'a été entreprise sous ce titre. Le code de gérance (`md_locative`), le grand livre (`md_cptable/grand_livre.py`) et les règlements existent et sont testés sur SQLite, mais ils sont **préexistants** à ce programme et ne comptent pas comme avancement de P1.

Prérequis : P0-16 et P0-17 (PostgreSQL), car toute écriture comptable ou concurrente doit être prouvée sous PostgreSQL (DB-07, DB-09).

| N° | Tâche vérifiable | Dépendances | Critère d'acceptation | État |
|---|---|---|---|---|
| P1-01 | Brancher le règlement de loyer au grand livre : `enregistrer_reglement` appelle `passer_ecriture` dans la même transaction ; l'annulation extourne (DB-01) | D-FIN-1, D-FIN-2 (validation expert-comptable) ; `ARCH-D03` ; P0-16 | un règlement crée une écriture équilibrée ; son annulation crée l'extourne ; `balance()` = somme des `MouvementLoyer` (`05` DB-01) | BLOQUÉ (décision et validation externe) |
| P1-02 | Retirer la double comptabilité : verrouiller ou migrer `OPERATION_DIVERSE` (DB-02) | P1-01 | `OPERATION_DIVERSE` ne supprime plus ; aucun `.delete()` sur ce modèle (`05` DB-02) | DÉCISION ATTENDUE |
| P1-03 | PROTECT/archivage à la place de CASCADE sur les clés financières et juridiques (DB-03) ; `md_finance/models.py:57` | P0-17 | supprimer un propriétaire ayant une OD lève `ProtectedError` (`05` DB-03) | PLANIFIÉ dans `05`, non démarré |
| P1-04 | Déclencheurs d'immuabilité en base sur `EcritureComptable`, `LigneEcriture`, `MouvementLoyer` (DB-15) | P0-16 | un `UPDATE` SQL brut est refusé sous PostgreSQL | non démarré |
| P1-05 | Politique d'arrondi unique ; devise validée ISO 4217 ; décision 2 ou 3 décimales des échéances (DB-05, D-L4-02) | décision produit | propriété « somme des échéances = capital + intérêts » ; refus de `devise="XXX"` (`05` DB-05) | DÉCISION ATTENDUE |
| P1-06 | Quittance persistée et immuable, numéro séquentiel par agence (DB-06) | validation juridique des quittances (`md_locative/relances.py`, en-tête) | deux règlements simultanés de même clé → un seul mouvement ; `rapprocher` vide (`05` DB-06) | non démarré |
| P1-07 | Index `(organisation, date_*)` après `EXPLAIN` ; `assertNumQueries` sur les listes (DB-08, D-PERF-3) | P0-16 | `EXPLAIN` sur PostgreSQL ; nombre de requêtes constant (`05` DB-08) | non démarré |
| P1-08 | Agence obligatoire (`organisation` NOT NULL) après contrôle des données (DB-10) | recette PostgreSQL | `COUNT(*) WHERE organisation_id IS NULL` = 0, puis migration (`05` DB-10) | non démarré |
| P1-09 | Règles légales de bail contrôlées (préavis, durée, plafond de révision, restitution du dépôt) (D-L3-01) | **BLOQUÉ** : juriste | sources légales validées | BLOQUÉ |
| P1-10 | Cycle de vie : sortie du locataire et portail (D-R-04), restitution du dépôt avec écriture (D-L3-02), avenant et échéancier (D-L3-03), rentabilité réelle (D-L4-01), devises dans le relevé (D-L4-03) | décisions D-R-04, D-L4-01 | tests de clôture des sources `dettes/*.md` | DÉCISION ATTENDUE |
| P1-11 | Relecture D-R-01, D-R-02 (portail non revérifié, état des lieux sans verrou) | aucune | tests de clôture de `dettes/R-relecture-fusion.md` | non démarré (gravité élevée) |
| P1-12 | Découper `md_cptable/views.py` (1 021 lignes) ; sens de dépendance `core`/`md_*` (ARCH-D01, ARCH-D02) | décisions ARCH-D01, ARCH-D02 | aucun fichier > 800 lignes ; test d'AST sans paire `core ↔ md_*` | DÉCISION ATTENDUE |
| P1-13 | `md_syndic` / `md_transaction` | **périmètre validé par l'humain d'abord** (ARCH-D04) | non défini : le périmètre est la première livraison | **non démarré, volontairement** |

Critère de sortie de P1 : P0 close sur PostgreSQL, P1-01 à P1-04 prouvés sous PostgreSQL, aucune dette critique ouverte dans `08` (DB-01 en particulier).

## 4. P2 — GED, OCR, conformité (non démarrée, 0 %)

**État réel** : `md_GED` et `md_conformite` existent et sont testés sur SQLite (`03`) ; le moteur OCR est absent ; la matrice réglementaire est vide ; rien de P2 n'a été entrepris comme tâche de ce programme.

| N° | Tâche vérifiable | Dépendances | Critère d'acceptation | État |
|---|---|---|---|---|
| P2-01 | Téléversements : contrôle des octets magiques, plafond de corps côté proxy, antivirus si réouverture par des tiers, service de `/media/` documenté (SEC-11) | P0-12 à P0-14 (proxy) | faux `.pdf` texte refusé ; `curl --data-binary @13Mo` → 413 (`04` SEC-11) | non démarré |
| P2-02 | Unicité et MIME de `FICHE_DOCUMENT` (MOD-06) | aucune | à écrire (source : À VÉRIFIER) | non démarré |
| P2-03 | Moteur d'OCR et lecture des scans (D-L1-01) | **BLOQUÉ** : moteur externe à choisir | test sur scans synthétiques identifiés (`dettes/L1-pilote.md`) | BLOQUÉ |
| P2-04 | Matrice réglementaire validée par un juriste, moteur fail-closed branché (MOD-05) | **BLOQUÉ** : validation juridique (`docs/MATRICE_REGLEMENTAIRE_STRUCTURE.md`) | aucune règle codée de mémoire (`docs/TRANSFORMATION_MASTER_PLAN.md` §2) | BLOQUÉ |
| P2-05 | Cinq documents juridiques sur six publiés ; réacceptation (CGV, mentions légales, confidentialité, DPA, cookies) | **BLOQUÉ** : textes finaux à fournir | publication en base ; lien d'assistance (D-L2-05) | BLOQUÉ |
| P2-06 | Lien bail-bien et échéance de conformité-bien (D-L1-04) ; état des lieux signé et horodaté (D-L3-05) | décision de preuve | tests de clôture des sources | DÉCISION ATTENDUE |

Critère de sortie de P2 : isolation (P0-19 à P0-21) et sauvegarde (P0-18) closes ; matrice validée ; aucune règle légale non sourcée.

## 5. P3 — Automatisation et intégrations (non démarrée, 0 %)

**État réel** : un moteur de tâches d'affichage existe (`core/taches.py`), aucune file asynchrone ; `abonnements/paiement.py` fournit un contrat de notification sans fournisseur réel ; la fédération d'identité est prouvée sur jetons de test signés seulement. **Lot L5 « Terrain et connexions » : TODO, aucune trace** (`docs/livraison/AVANCEMENT.md`).

| N° | Tâche vérifiable | Dépendances | Critère d'acceptation | État |
|---|---|---|---|---|
| P3-01 | Fédération réelle Google, Microsoft, Apple (D-P1-01) | **BLOQUÉ** : identifiants OAuth | recette contre les vrais fournisseurs ; secret client Apple, relais d'e-mail | BLOQUÉ |
| P3-02 | Paiement réel via un fournisseur signé (INV-13, D-SAAS-1) | **BLOQUÉ** : fournisseur et prix | notification signée rejouée ; idempotence déjà testée (`abonnements/models.py:106`) | BLOQUÉ |
| P3-03 | Capteurs et parcours de fuite d'eau (INV-12) | **BLOQUÉ** : matériel ; sans capteur réel le statut reste « intégration terrain non vérifiée » (mandat INV-12) | rejeu synthétique identifié (mandat §3) | BLOQUÉ |
| P3-04 | Envoi d'e-mail du lien de portail (D-L3-04) ; vérification d'adresse par jeton (D-P1-04, SEC-08) | décisions D-P1-04 | inscription refusée avant confirmation, acceptée après, lien expirant (`04` SEC-08) | DÉCISION ATTENDUE |
| P3-05 | Tâches asynchrones, relances planifiées, exécution planifiée de la suite (`--shuffle`, horloge avancée) | besoin à prouver (ARCH-D02 : aucune file tant qu'aucun besoin) ; CI distante (D-GOV-5) | à définir lors de la première tâche retenue | non défini |
| P3-06 | Observabilité externe (erreurs, métriques) (D-SAAS-3) | ARCH-D07 | à définir | DÉCISION ATTENDUE |

Critère de sortie de P3 : preuves externes réelles ou mention explicite « simulé » (`docs/livraison/RECETTE.md`, niveaux de preuve).

## 6. P4 — IA (non démarrée, 0 %)

**État réel** : hors de la fondation par décision acquise (`docs/ARCHITECTURE_TO_BE.md` §3.6, §5). Conditions préalables posées par ce document : données propres, une agence par compte, isolation prouvée, piste d'audit. Le projet ne contient pas de données à apprendre. Le langage libre est indisponible faute de fournisseur de modèle configuré (D-L1-07). Le cadre IA (`docs/ops/CADRE_IA.md` §6) est à signer avant toute passerelle (D-GOV-3).

| N° | Tâche vérifiable | Dépendances | Critère d'acceptation | État |
|---|---|---|---|---|
| P4-01 | Signature du cadre IA et des décisions « zéro saisie » (D-GOV-3) | **décision humaine** | document signé | DÉCISION ATTENDUE |
| P4-02 | Fournisseur de modèle choisi selon le RGPD (UE), aucune donnée personnelle réelle | P4-01 | à définir | non démarré |
| P4-03 | Recommandations explicables soumises à validation humaine, jamais d'action autonome (`docs/ARCHITECTURE_TO_BE.md` §3.6) | P1 closes, P0-19 à P0-21 | à définir | non démarré |

Critère de sortie de P4 : non défini ; ne pas démarrer avant P1 et P2.

## 7. Risques de la feuille de route

| Risque | Source | Parade |
|---|---|---|
| Un P0 déclaré fini sur la foi de la suite SQLite | TEST-02, DB-07 | P0-16 obligatoire avant toute clôture de P0 |
| Correctifs du 22/12/2026 non déployés, serveur différent du dépôt | `docs/livraison/AVANCEMENT.md` | CH-30 : décision de déploiement, puis mesure serveur de SEC-02 |
| Écriture comptable irréversible figée sur un plan non validé | DB-01, D-FIN-1 | P1-01 bloqué tant que la validation n'est pas obtenue |
| Capacité (6 h par semaine) | `docs/TRANSFORMATION_MASTER_PLAN.md` §2, §5 | pas de chiffrage d'effort dans ce document : aucune source ne l'établit pour P0 à P4 |
| CI distante jamais démarrée | D-GOV-5 | validation locale par `scripts/ci.sh` en attendant |

## 8. Ce que ce document ne contient pas

Aucune estimation d'effort ni de calendrier (aucune source ne l'établit pour ces phases). Aucune tâche P1 à P4 n'est affirmée « en cours ». Les pourcentages de P1 à P4 sont des 0 % de comptage, non des estimations.
