# MASTER_PROGRESS — suivi des chantiers de transformation

Date : 22/12/2026 · Branche `livraison/v2-premium` · dépôt lu à `3affcc0` · suite complète du 22/12/2026 sur `4695b5d`. Serveur de recette 192.168.88.148 : code `8d04ef7` (poussé et déployé le 22/12/2026, après sauvegarde `abad-20261222T135855Z.dump`) ; ancienne mention : `574497b` ; les correctifs plus tardifs ne sont pas déployés (`docs/livraison/AVANCEMENT.md`).

> **Mise à jour du 22/12/2026 après déploiement (prévaut sur les lignes ci-dessous qui disent « non déployé »).** `livraison/v2-premium` a été poussée sur GitHub (`5cc835f..8d04ef7`) puis déployée sur la 148 après sauvegarde de la base (`abad-20261222T135855Z.dump`). Suite complète sur `8d04ef7` : **3 878 tests, OK, 24 ignorés**, SQLite (PostgreSQL non exécuté). Vérifié sur la 148 : conteneurs sains, `manage.py check` sans anomalie, aucune migration en attente, `.env` absent de l'image `app` reconstruite (SEC-01 pour cette image), `Cache-Control: no-store, private`, `Permissions-Policy` et CSP en rapport seul présents (SEC-04, SEC-05), page protégée sans session → 302 vers `/XXL-IMMO?next=…` (UX-02), durée d'inscription égalisée (SEC-02 : médianes 0,853 s / 0,845 s). **CH-03, CH-05, CH-12 (hors HSTS), CH-18 et CH-30 sont donc déployés** ; HSTS, CSP bloquante, journaux gunicorn (jetons dans le chemin), rotation des secrets, certificat de confiance et SEC-03 restent ouverts. Les chiffres de P0 sont recalculés dans `09_MASTER_ROADMAP.md` §2.2.


Documents liés : `08_TECHNICAL_DEBT_REGISTER.md` (dettes), `09_MASTER_ROADMAP.md` (phases P0 à P4, calcul de l'avancement de P0), `02_ARCHITECTURE_TO_BE.md` (décisions ARCH-Dnn), `01` et `03` à `07` (diagnostics).

## 1. Tableau de bord de direction

### 1.1 Avancement réel

| Phase | Avancement | Base du chiffre |
|---|---|---|
| P0 Stabilisation | **33,3 %** démontré (8 tâches sur 24, après déploiement du 22/12/2026) ; aucune correction locale en attente | `09` §2.2 : tâches listées, preuve citée pour chaque « fait » |
| P1 Cœur métier | **0 %**, non démarrée | `09` §3 |
| P2 GED, OCR, conformité | **0 %**, non démarrée | `09` §4 |
| P3 Automatisation et intégrations | **0 %**, non démarrée | `09` §5 |
| P4 IA | **0 %**, non démarrée | `09` §6 |

Le chiffre de P0 est un rapport de comptage de tâches de poids égal, non un rapport d'effort. Aucune estimation de calendrier n'existe dans les sources.

### 1.2 Chantiers (32 suivis au §3)

| Statut officiel | Nombre | Chantiers |
|---|---|---|
| DONE | **0** | aucun |
| VERIFIED | 4 | CH-05, CH-07, CH-10, CH-15 |
| TESTING | 0 | — |
| IMPLEMENTED | 3 | CH-03, CH-06, CH-18 |
| IN_PROGRESS | 1 | CH-28 |
| READY | 1 | CH-13 |
| PLANNED | 11 | CH-04, 08, 09, 12, 14, 16, 17, 19, 23, 26, 27 |
| ANALYZING | 1 | CH-24 |
| DISCOVERED | 1 | CH-01 |
| BLOCKED | 10 | CH-02, 11, 20, 21, 22, 25, 29, 30, 31, 32 |
| REJECTED | 0 | — |

- **Terminés** : 0. Aucun chantier ne remplit les cinq conditions de DONE (voir §2).
- **En cours** : 4 (IMPLEMENTED ×3 + IN_PROGRESS ×1) ; 1 prêt à démarrer (CH-13, PostgreSQL).
- **Bloqués** : 10 (CH-02, 11, 20, 21, 22, 25, 29, 30, 31, 32), tous par une action ou une décision humaine ou par un tiers (colonne « Dépendances » du §3).

### 1.3 Tests

| Mesure | Résultat | Source |
|---|---|---|
| Suite complète du 22/12/2026 sur `4695b5d` | **3 853 tests exécutés, OK, 0 échec, 24 ignorés**, base **SQLite** | journal de la suite communiqué pour cette mission ; **non versionné dans le dépôt** (comme les journaux de `RAPPORT_INTERVENTION_2026-12-22.md` §3) |
| Écart avec la suite précédente (`067009e`, 3 837 tests) | + 16 tests | cohérent avec les 16 méthodes de test ajoutées par `28c5501`/`4a0292b` (7), `50f2ec1` (4), `eb82226` (1), `fad63cf` (3 + 1 net) — comptage par lecture du rédacteur |
| Tests **échoués** | **0** sur `4695b5d`. Historique du 22/12 : `4446f45` (code alors déployé) 3 830 tests, **7 échecs** (6 `test_siret`, cache partagé ; 1 `test_feuilles_de_style`, copies d'agents) ; après fusion de `c7a8611`, **1 échec** (ancien test `EmailDejaUtiliseTests`) corrigé par `067009e` | `docs/livraison/RAPPORT_INTERVENTION_2026-12-22.md` §3 |
| Tests **non exécutés** | PostgreSQL (dont 19 tests de concurrence réelle), E2E (0 existant), couverture globale actuelle, `scripts/ci.sh` complet, CI distante (`startup_failure` depuis au moins le 2026-11-26, D-GOV-5) | `07` TEST-02, TEST-03, TEST-04 ; `docs/DETTES_TECHNIQUES.md` D-GOV-5 |
| Les 24 ignorés | non rapprochés fichier par fichier de la lecture (≈ 24–25) | `07` TEST-02 |

### 1.4 Régressions

- **Aucune régression applicative établie** par la suite du 22/12/2026.
- Le seul rouge de fin de journée (1 test après `c7a8611`) était un ancien test qui attendait l'ancienne page de refus ; il a été **réécrit** (`067009e`) pour le contrat D-R-03. Ce n'est pas un défaut applicatif, mais c'est un test modifié pour suivre un changement de comportement : la conception D-R-03 reste à confirmer par l'humain (`RAPPORT_INTERVENTION` §6 point 3).
- La suite ne prouve rien sur le **code déployé** `574497b`, qui n'est pas celui de `4695b5d`.

### 1.5 Risques critiques

| Risque | Gravité | Source | État |
|---|---|---|---|
| Grand livre en partie double alimenté par aucun code de production : comptabilité exposée en lecture seule, illusion de complétude | CRITIQUE | DB-01 ; `03` ligne `md_cptable` | CONFIRMÉ, non corrigé, DÉCISION ATTENDUE (`02` ARCH-D03) |
| Secrets de l'historique Git non révoqués | élevée | D-GOV-1 | action humaine non faite |
| Image Docker contenant `deploy/local/.env` (clé secrète, mots de passe) | Élevée | SEC-01 | corrigé en local, non déployé ; build réel non vérifié ; rotation d'une image déjà partagée non établie |
| Sauvegardes sans planification, chiffrement ni copie hors site ; exercice de restauration antérieur à l'état actuel | HAUTE | DB-13 | non corrigé |
| Suite et migrations jamais exécutées sur PostgreSQL ; concurrence réelle non prouvée | HAUTE | TEST-02, DB-07, DB-12 | non corrigé |
| `makemigrations --check` global en échec ; e-mail non unique en base | HAUTE | DB-04, D-P1-07 | non corrigé |
| Cascades sur des données financières et juridiques ; opérations diverses modifiables et supprimables | HAUTE | DB-03, DB-02 | non corrigé |
| Accès externe (portail) non revérifié après émission ; écritures d'état des lieux lues sans verrou | Élevée | D-R-01, D-R-02 | non corrigé |
| Le serveur de recette n'exécute pas les correctifs : lien de connexion 404, `<title>` brut, durée d'inscription mesurée 1,45 s / 0,05 s | — | `RAPPORT_INTERVENTION` §5, SEC-02 | corrigé en local seulement |
| Absence d'en-têtes HSTS, CSP, Permissions-Policy et de `Cache-Control` ; certificat auto-signé | Moyenne | SEC-04, SEC-05 ; `RAPPORT_INTERVENTION` §5 | corrigé en local (`2d9650f`), non déployé ; HSTS et CSP bloquante restent à décider |
| Valeur légale de la conformité et cinq documents juridiques non validés ou non publiés | Élevée | MOD-05, D-L3-01 ; `RAPPORT_INTERVENTION` §5 | BLOQUÉ |

### 1.6 Dette résiduelle (comptage du registre `08` §9)

125 lignes de dette numérotées (SEC 16, UX 18, DB 15, TEST 11, ARCH + MOD 14, D-* de livraison 51), hors 35 dettes historiques de `docs/DETTES_TECHNIQUES.md`.

- **Corrigées en local avec test** : 6 (SEC-01, UX-01 à UX-04, TEST-01), **dont 0 déployée** ; **partielles** : 4 (SEC-02, UX-05, D-R-03, D-R-08) ; **non corrigées** : 115, dont 3 constats d'information.
- Gravité ouverte : 1 critique (DB-01) ; 5 hautes en base et tests (DB-02, DB-03, DB-04, DB-13, TEST-02) ; 9 « élevées » de livraison ouvertes ou partielles (D-P1-01, D-R-01, D-R-02, D-R-03, D-P1-03, D-P1-05, D-P1-07, D-R-10, D-L3-01) ; 3 « élevées » d'architecture et de modules (ARCH-01, ARCH-02, MOD-05). Les échelles de gravité des sources diffèrent ; ces nombres ne se somment pas sans réserve.
- Comptage de lignes, non d'effort ni de coût.

### 1.7 Décisions humaines attendues

| N° | Décision | Source |
|---|---|---|
| 1 | Périmètre comptable : brancher les règlements au grand livre ou documenter la lecture seule ; validation du plan comptable et du compte mandant par un expert-comptable | ARCH-D03, DB-01, D-FIN-1, D-FIN-2 |
| 2 | Pousser les commits du 22/12/2026 et redéployer la 148 ; ensuite refaire la mesure serveur de SEC-02 ; GO / NO-GO | `RAPPORT_INTERVENTION` §6 points 1 et 2 |
| 3 | Rotation des secrets de l'historique Git ; droits sur le code ; rotation des secrets si une image contenant `deploy/local/.env` a été partagée | D-GOV-1, SEC-01, `docs/TRANSFORMATION_MASTER_PLAN.md` §5 |
| 4 | Périmètre de `md_syndic` et `md_transaction` (copropriété gérée ou référencée ; vente/location, honoraires) avant tout développement | ARCH-D04, D-L3-06, D-L3-07 |
| 5 | PostgreSQL 16 comme base de référence ; choix du correctif de `auth.User` ; unicité de l'e-mail en base | ARCH-D06, DB-04, D-P1-07 |
| 6 | Emplacement de la couche supérieure à `core` ; amendement de la cible « une couche `services` par domaine » | ARCH-D01, ARCH-D02 |
| 7 | Sauvegarde : destination hors site, clé de chiffrement, coût | ARCH-D05, D-SAAS-4 |
| 8 | Confirmer la conception D-R-03 (pas de page de refus, e-mail d'information) ; D-R-04 (portail d'un bail sorti) ; purge des 10 comptes de recette | `RAPPORT_INTERVENTION` §6 points 3 à 5 |
| 9 | E2E navigateur (QA-5) ; protection de branche (QA-3) | TEST-03, TEST-11 |
| 10 | Mode démo et inscription publique du serveur (données fictives seulement ?) ; annuaire de prestataires global ou par agence ; durée HSTS | SEC-15, SEC-12, ARCH-D08 |
| 11 | À fournir : identifiants OAuth des 3 fournisseurs, textes des 5 documents juridiques, certificat interne installé, e-mail du premier gérant et nom d'agence | `RAPPORT_INTERVENTION` §6 point 6 |

### 1.8 Prochaines actions (ordre proposé)

1. Obtenir **une** exécution verte de la suite sur PostgreSQL 16 (CH-13) : elle conditionne P0 et P1.
2. Décider du déploiement des correctifs du 22/12 (CH-30), puis mesurer SEC-02 sur le serveur et clore SEC-01 par un `docker build` réel.
3. Mettre à jour `04`, `06`, `07` et les documents périmés listés en `01` §6 (CH-09).
4. Trancher les décisions 1, 4, 5 du §1.7, qui bloquent P1.
5. En-têtes de sécurité et cache (CH-12), après décision sur la durée HSTS.

## 2. Règles de statut appliquées

Statuts officiels : DISCOVERED, ANALYZING, PLANNED, READY, IN_PROGRESS, BLOCKED, IMPLEMENTED, TESTING, VERIFIED, DONE, REJECTED.

- **IMPLEMENTED ≠ VERIFIED** : IMPLEMENTED = code livré dans le dépôt ; VERIFIED = prouvé par un test nommé ou une mesure citée, avec réserves écrites.
- **VERIFIED ≠ DONE** tant que la documentation, les dépendances et les critères d'acceptation ne sont pas satisfaits.
- **DONE** exige : code livré, tests passés, revue, sécurité contrôlée, documentation à jour, aucun défaut bloquant connu, preuves. **Aucun chantier ne l'atteint** : aucune revue indépendante des commits du 22/12/2026 n'est documentée, les audits `04`, `06`, `07` n'ont pas été mis à jour, et rien n'est déployé.
- Interprétation du rédacteur, non fixée par le master prompt : PLANNED = correction et test de clôture écrits dans un audit ; READY = PLANNED sans décision ni dépendance externe en attente ; ANALYZING = constat établi, décision de conception en attente.
- Responsables : **CC** = Claude Code (réalisation technique, mandat `XXL-Lockimmo_Mission_Claude_Code_V2.md`) ; **HUM** = propriétaire ou administrateur du dépôt et du serveur (décision ou action) ; **EXT** = tiers (juriste, expert-comptable, fournisseur). Aucun nom de personne n'est établi dans les sources.

## 3. Chantiers

Les colonnes « Fichiers », « Tests », « Preuves » citent les sources ; une cellule « — » signifie qu'aucun élément n'existe.

### 3.1 P0 — Stabilisation

| ID | Description | Resp. | Dépendances | Statut | Fichiers concernés | Tests | Résultats | Risques | Preuves | Prochaine action |
|---|---|---|---|---|---|---|---|---|---|---|
| CH-01 | Artefacts du dépôt : PDF/PNG/ZIP non suivis à la racine, `.claude/`, 358 fichiers dans `media/` et `private_media/` (P0-01, P0-02) | HUM puis CC | décision sur ce qui se garde | DISCOVERED | racine du dépôt ; `media/`, `private_media/` | aucun test de garde (TEST-06) | non traité | pollution de la suite ; références de conception perdues si suppression à l'aveugle | `git status --short` ; `07` TEST-06 | HUM : trier ; CC : test de garde de non-pollution |
| CH-02 | Rotation des secrets de l'historique Git (P0-03) | HUM | accès administrateur | BLOCKED | — (hors dépôt) ; `docs/ops/ROTATION_SECRETS.md` | — | non faite | exposition de secrets passés | D-GOV-1 | HUM : renouveler, puis consigner la date |
| CH-03 | Fichiers `.env` imbriqués exclus du contexte Docker (SEC-01, P0-04) | CC | déploiement ; `docker build` | IMPLEMENTED | `.dockerignore` | `tests/test_container_files.py` (1 test ajouté) | suite 3 853 OK ; test lit `.dockerignore` | build réel non vérifié ; image déjà partagée non assainie ; `*.zip/*.pdf/*.patch` non exclus | `eb82226` | construire l'image, exécuter `test ! -e /app/deploy/local/.env` ; décider des motifs `*.zip/*.pdf/*.patch` |
| CH-04 | Configuration de production : session (SEC-10), Redis et proxy TLS (SEC-07), mode démo (SEC-15), `/admin/` (SEC-13) (P0-06) | CC ; HUM pour SEC-15 | décision SEC-15 | PLANNED | `src/settings.py`, `src/cacheurl.py`, `deploy/local/*` | — | non traité | déni de service par compteur partagé derrière un proxy ; session de 14 jours | `04` SEC-07, 10, 13, 15 | HUM : trancher SEC-15 ; CC : réglages et tests de réglages |
| CH-05 | Page d'organisation (`<title>`, doublons, `id`), `LOGIN_URL`, test d'anonyme (UX-01 à UX-04, P0-05) | CC | déploiement ; mise à jour de `06` | VERIFIED | `comptes/templates/comptes/organisation.html`, `_confirmation.html`, `src/settings.py` | `tests/test_gabarits_titres_et_ids.py` (3), `tests/test_reacceptation_cgu.py` (2 tests de redirection) | suite 3 853 OK | rendu navigateur non vu ; non déployé ; `06` toujours « ouvert » | `fad63cf`, merge `4695b5d` | déployer (CH-30) ; mettre `06` à jour |
| CH-06 | Garde générique des titres et des `id` (UX-05) | CC | — | IMPLEMENTED | `tests/test_gabarits_titres_et_ids.py` | 3 pages seulement | OK | une garde sur 3 pages n'est pas une garde générique | `fad63cf` | étendre à toutes les pages authentifiées énumérées |
| CH-07 | Isolation du cache entre les tests (TEST-01, P0-07) | CC | — | VERIFIED | `src/test_runner.py` | `tests/test_isolation_cache.py` (7) | suite 3 853 OK ; 6 des 7 échecs de `4446f45` avaient cette cause | tests de clôture (b), (c) de `07` non rejoués ; autres instabilités (CH-08) | `28c5501`, `4a0292b` | rejouer (b) et (c) ; clore CH-08 |
| CH-08 | Instabilités restantes : horloge (TEST-05), états globaux (TEST-06), ordre (TEST-09) (P0-08) | CC | CH-13 (rejeu sous PostgreSQL) | PLANNED | `tests/test_scalingo.py:16`, 37 fichiers d'horloge | — | non traité | bombes à retardement de dates | `07` TEST-05, 06, 09 | utilitaire d'horloge figée ; `--shuffle` hebdomadaire |
| CH-09 | Réconciliation des documents techniques avec le code (P0-09) | CC | `01` §6, DB-14 | PLANNED | `docs/ARCHITECTURE_AS_IS.md`, `ARCHITECTURE_REFERENCE.md`, `FEATURE_INVENTORY.md`, `IMPLEMENTATION_STATUS.md`, `DATA_QUALITY.md`, `QA_STRATEGY.md`, `livraison/dettes/L3-gerance.md`, `04`, `06`, `07` | test de comparaison chiffrée proposé (DB-14) | 14 écarts relevés ; 0 corrigé | décisions prises sur des chiffres périmés | `01` §6 ; `05` DB-14 | mettre à jour par lots ; test d'introspection |
| CH-10 | Redirection HTTP → HTTPS sur le proxy de recette (P0-10) | CC | — | VERIFIED | `deploy/local/Caddyfile` | requêtes HTTP de recette (≈ 375), pas de test automatisé | 308 vers `https://` | téléphone réel non essayé | `1a079fc` ; `docs/livraison/RECETTE.md` | essai sur un téléphone ; ajouter un test de configuration |
| CH-11 | Certificat reconnu par les appareils (P0-11) | HUM | installation de l'autorité interne | BLOCKED | `deploy/local/Caddyfile` | — | auto-signé | avertissement ou blocage sur mobile | `RAPPORT_INTERVENTION` §5 | HUM : installer l'autorité ou choisir un certificat public |
| CH-12 | En-têtes de sécurité et cache : HSTS, CSP (Report-Only), Permissions-Policy, `no-store` (SEC-04, SEC-05, UX-18, P0-12 à P0-14) | CC ; HUM pour HSTS | durée HSTS ; déploiement | IMPLEMENTED (local, `2d9650f`, `18167dd`, non déployé) | `deploy/local/Caddyfile`, `deploy/demo/Caddyfile`, `src/settings.py`, un middleware à créer | — | 17 tests `tests.test_en_tetes_securite` OK ; suite complète non relancée depuis la fusion | CSP stricte d'emblée casserait le rendu (UX-13, UX-09) | `04` SEC-04, 05 | décider la durée ; middleware `no-store` en premier |
| CH-13 | Suite et migrations sous PostgreSQL 16 ; `makemigrations --check` global (TEST-02, DB-07, DB-12, DB-04, P0-16, P0-17) | CC | PostgreSQL 16 éphémère local | READY | `scripts/ci.sh`, `.github/workflows/ci.yml`, `accounts/models.py:11-16` | 19 tests de concurrence réelle jamais exécutés | non exécuté | écarts SQLite/PostgreSQL non mesurés ; code de retour 1 de `makemigrations --check` | `07` TEST-02 ; `05` DB-04 | lancer la suite sur PostgreSQL 16 et archiver la sortie |
| CH-14 | Sauvegarde planifiée, chiffrée, restauration rejouée (DB-13, P0-18) | CC ; HUM pour la destination | ARCH-D05 | PLANNED | `scripts/backup.sh`, `restore.sh`, `restore_drill.py` ; `docs/ops/SAUVEGARDE.md` | `test_backup_restore` (ignoré sous SQLite en partie) | outillage présent, exploitation absente | perte de données ; `private_media` non couverts | `05` DB-13 | décider destination et clé ; rejouer l'exercice sur PostgreSQL 16 |
| CH-15 | Balayage automatique d'isolation inter-agences (P0-19) | CC | — | VERIFIED | `tests/test_balayage_inter_comptes.py`, `core/scope.py` | 308 routes à paramètres, 219 sans | suite 3 853 OK (SQLite) | non testé sur le serveur ; lacunes TEST-08 | `07` TEST-08 ; `04` §3 | voir CH-16 |
| CH-16 | Extension du balayage (POST sans paramètre, lecture seule, `ignorees == 0`) ; fiche prestataire (SEC-12) (P0-20, P0-21) | CC ; HUM pour SEC-12 | CH-13 ; décision SEC-12 | PLANNED | `tests/test_balayage_inter_comptes.py`, `core/views_graphe.py:113` | — | non traité | fuite de noms de prestataires entre agences | `04` SEC-12 ; `07` TEST-08 | trancher SEC-12 ; étendre le balayage |
| CH-17 | Trois parcours E2E navigateur (P0-22 à P0-24) | CC ; HUM pour QA-5 | décision QA-5 ; Playwright épinglé | PLANNED | `tests_e2e/` à créer ; `requirements-dev.txt` | 0 existant | non traité | rendu, focus clavier, débordement jamais prouvés | `07` TEST-03 | décider QA-5 ; écrire le parcours 1 |

### 3.2 Hors liste P0 mais ouverts

| ID | Description | Resp. | Dépendances | Statut | Fichiers concernés | Tests | Résultats | Risques | Preuves | Prochaine action |
|---|---|---|---|---|---|---|---|---|---|---|
| CH-18 | Égalisation de la durée d'inscription (SEC-02, D-R-03 volet durée) | CC | déploiement ; mesure serveur | IMPLEMENTED | `accounts/views.py`, `accounts/utility/function.py` | `tests/test_inscription_egalisation_duree.py` (4) | suite 3 853 OK ; le test couvre le hachage, pas la durée | écart 1,45 s / 0,05 s non démontré résorbé ; écritures, signal d'agence et e-mail non égalisés | `50f2ec1` | déployer, mesurer ≥ 30 appels par branche ; ajouter le test de médiane |
| CH-19 | Authentification résiduelle : connexion à deux hachages (SEC-03), vérification d'adresse (SEC-08, D-P1-04), validateur de similarité (SEC-09), D-P1-03, D-P1-05 | CC | décisions D-P1-04, D-P1-07 | PLANNED | `accounts/authentication.py`, `accounts/views.py`, `accounts/forms.py` | — | non traité | énumération de comptes par le temps de connexion ; adresse réservable par un tiers | `04` SEC-03, 08, 09 | traiter SEC-03 avec CH-18 (même cause) |
| CH-20 | Fédération réelle Google, Microsoft, Apple (D-P1-01) | EXT | identifiants OAuth | BLOCKED | `identites/` | `test_identites_*`, `test_p1_fournisseurs` (jetons de test signés) | SIMULÉ seulement | conformité réelle non éprouvée | `docs/livraison/RECETTE.md` | HUM : fournir les identifiants |
| CH-21 | Documents juridiques : 5 sur 6 non publiés ; lien d'assistance (D-L2-05) | EXT | textes finaux | BLOCKED | `core/documents_juridiques/` | — | CGU V1.0 publiées | ouverture publique impossible | `RAPPORT_INTERVENTION` §5 | HUM : fournir les textes |
| CH-22 | Grand livre branché aux règlements ; opérations diverses ; déclencheurs d'immuabilité (DB-01, DB-02, DB-15, D-FIN-3) | CC ; EXT (expert-comptable) | D-FIN-1, D-FIN-2 ; CH-13 | BLOCKED | `md_cptable/grand_livre.py`, `md_locative/reglements.py`, `md_cptable/views.py` | `tests/test_grand_livre.py` (service seul) | DB-01 non corrigé | écriture irréversible sur plan non validé | `05` DB-01 ; `02` ARCH-D03 | HUM : trancher le périmètre ; EXT : valider le plan comptable |
| CH-23 | Cascades → PROTECT, archivage (DB-03) | CC | CH-13 | PLANNED | modèles `md_cptable`, `md_finance`, `md_locative`, `md_travaux` | — | non traité | suppression d'un compte emportant des données financières | `05` DB-03 | migration PROTECT sur les clés financières |
| CH-24 | Cycle `core` ↔ `md_*`, entonnoir `md_locative`, imports tardifs (ARCH-01 à ARCH-03) | CC ; HUM pour l'emplacement | décision ARCH-D01 | ANALYZING | `core/recherche.py`, `relations.py`, `graphe.py`, `fiche_bien.py`, `qualite_donnees.py`, `maintenance.py`, `views_graphe.py`, `core/demo/` | test d'AST proposé, non écrit | 17 paires en cycle (`01` §2) | tout changement de `core` touche 14 applications | `01` §2 ; `02` ARCH-D01 | HUM : choisir l'emplacement ; CC : test de garde |
| CH-25 | `md_syndic` et `md_transaction` (ARCH-04, D-L3-06, D-L3-07) | HUM | périmètre validé | BLOCKED | `md_syndic/`, `md_transaction/`, `md_finance/models.py:57` | 0 test | non développés (volontairement) | CASCADE latent ; dépendance de schéma pour 3 applications | `01` §1 ; `02` ARCH-D04 | HUM : définir le périmètre ; CC : durcir la clé de `md_finance` après décision |
| CH-26 | Relecture D-R-01 à D-R-11 (portail, état des lieux, export, rentabilité…) | CC | — | PLANNED | `md_locative/`, `md_etat_lieu/` | tests de clôture des sources `dettes/R-relecture-fusion.md` | D-R-03 et D-R-08 partiels ; le reste ouvert | gravité élevée pour D-R-01, D-R-02 | `docs/livraison/DETTES.md` | traiter D-R-01 et D-R-02 en premier |
| CH-27 | UX/UI restant : statiques sans empreinte, jetons, catalogue de composants, héritage hors charte, pages d'erreur, double soumission (UX-06 à UX-14) | CC | — | PLANNED | `static/css/serenity.css`, gabarits hérités, `docs/design-system/` | `tests/test_design_tokens.py` à étendre | non traité | dette de rendu non mesurée sur navigateur | `06` | lots selon l'ordre de `06` §10 |
| CH-28 | Responsive et accessibilité sur appareil réel | CC ; HUM (appareils) | appareil ou navigateur | IN_PROGRESS | gabarits, CSS ; `docs/ux/verification/` | `tests/test_responsive_p2.py` (15) | 3 pages `/compte/*` à cibles < 44 px ; rendu non prouvé sur appareil | débordements invisibles aux tests de source | `docs/livraison/AVANCEMENT.md` « responsive » ; `06` UX-16, UX-17 | mesure sur navigateur (voir CH-17) |
| CH-29 | CI distante et gouvernance de branche (D-GOV-2, D-GOV-5, TEST-11, TEST-04) | HUM | accès administrateur du dépôt | BLOCKED | `.github/workflows/ci.yml` | jobs jamais démarrés | `startup_failure` | aucune validation distante ; seuil de couverture sur des chiffres périmés | `docs/DETTES_TECHNIQUES.md` D-GOV-5 | HUM : lever le blocage Actions |
| CH-30 | Déploiement des correctifs du 22/12/2026 sur la 148 (post-`574497b`) | HUM | décision de poussée et de redéploiement | BLOCKED | `Dockerfile`, code applicatif | suite sur `4695b5d` ne vaut pas pour le serveur | serveur ≠ dépôt | corrections non effectives ; mesure serveur de SEC-02 impossible | `docs/livraison/AVANCEMENT.md` | HUM : décider ; CC : sauvegarde puis déploiement documenté |
| CH-31 | L5 « Terrain et connexions » : OCR (D-L1-01), paiement réel (INV-13), capteurs (INV-12) | EXT | moteur OCR, fournisseur, matériel | BLOCKED | `md_locative/ocr.py`, `abonnements/paiement.py` | contrats simulés seulement | lot L5 : aucune trace de travail | preuves externes absentes | `docs/livraison/AVANCEMENT.md` | HUM/EXT : fournir les dépendances |
| CH-32 | Conformité : matrice réglementaire validée par un juriste (MOD-05, D-L3-01) | EXT | validation juridique | BLOCKED | `md_conformite/` | 29 fichiers de tests existants | moteur fail-closed, matrice vide | règle légale codée de mémoire interdite | `03` ligne `md_conformite` | HUM/EXT : obtenir la matrice |

## 4. Ce que ce suivi ne dit pas

- Il ne contient aucune estimation de calendrier ni d'effort : aucune source n'en fournit pour ces chantiers.
- Les statuts VERIFIED reposent sur des tests SQLite ; aucun chantier n'est vérifié sous PostgreSQL ni dans un navigateur.
- Les 24 tests ignorés de la suite et le journal complet du 22/12/2026 ne sont pas versionnés ; le chiffre 3 853 est celui communiqué pour cette mission.
- « Responsable » désigne un rôle, non une personne : aucune affectation nominative n'existe dans les sources.

## Mise à jour du 22/12/2026 (après `ca17381`)

Preuves : suite complète sur `8f78e09` = 3 994 tests, 24 ignorés, 1 échec (`tests.test_ci_contract`, avertissements `identites.W001/W002` du nouveau contrôle de déploiement), corrigé par `ca17381` ; cette correction n'a été vérifiée que par `tests.test_ci_contract` et `tests.test_sec07_check_deploiement` (37 OK), la suite complète n'a PAS été rejouée sur `ca17381`. SQLite uniquement, aucune exécution PostgreSQL.

| Id | État | Preuve | Reste à faire |
|---|---|---|---|
| SEC-03 (durée de connexion) | VERIFIED | `1cb9b53` ; médianes mesurées sur le 148 : 1,645 s (compte existant) / 1,637 s (inconnu) | écart de latence base non mesuré |
| SEC-06 (jetons dans les journaux) | VERIFIED sur le 148 | `b94a5bb`, `dff9ab8`, `0b4d8d9` ; 0 occurrence du jeton fictif dans les journaux après déploiement de `0b4d8d9` | jetons déjà écrits dans d'anciens journaux : à considérer comme exposés |
| SEC-07 (plafond par compte, cache partagé) | IMPLEMENTED (non déployé) | `757da22`, 33 tests | durée et seuil à décider ; verrouillage possible par un tiers (≤ 1 h) |
| SEC-09 (similarité mot de passe) | IMPLEMENTED (non déployé) | `757da22` | seuil 0,7 : « jean2026 » reste accepté ; longueur minimale (8 → 12) à décider |
| SEC-10 (inactivité de session) | IMPLEMENTED, désactivée par défaut | `757da22` | durée à décider (8 à 12 h proposées) |
| SEC-11 (contenu des fichiers) | IMPLEMENTED (non déployé), partiel | `68e2eb7`, 11 tests | antivirus et versioning BLOQUÉS (aucun moteur) ; plafond de corps Caddy non traité |
| AM-7 / PERF-2 | IMPLEMENTED | `0ec8811` : aucun N+1 trouvé ; index partiel `echeance_loyer_impayes` prouvé par `EXPLAIN QUERY PLAN` (SQLite) | `AddIndexConcurrently` sous PostgreSQL ; pagination de `rapprochement_reglements` non traitée |
| AM-9 / DB-05 (typages) | IMPLEMENTED (non déployé) | `9e12af7` ; migrations réversibles testées aller-retour sur SQLite | contrôle préalable des données du 148 (durées en jours, montants négatifs bloquent la migration) ; unité d'un nombre seul = mois (hypothèse) |
| TEST-05/06/08/09, UX-05 | IMPLEMENTED | `fb233fb`, `a3b941f`, `43c9300`, `c732c98` ; 0 défaut d'isolation inter-agences ; 1 défaut de robustesse corrigé (POST extranet sans identifiant : 500 → 410) | démonstration par comparaison seule du test de non-pollution non faite ; second sabotage de TEST-08 non fait |

Déploiement : le 148 tourne sur `0b4d8d9` (sauvegarde `abad-20261222T145428Z.dump`) ; il ne contient pas SEC-07/09/10, SEC-11, AM-7, AM-9. GitHub : `livraison/v2-premium` à `ce4ec5f` au moment de cette note.

## Mise à jour du 23/12/2026 (après `b56bc1c`)

Déploiement : la 148 tourne sur `5628280` (sauvegarde `abad-20261222T155854Z.dump`) et contient désormais SEC-07/09/10/11, AM-7 et AM-9, migrations appliquées. GitHub : `livraison/v2-premium` à `b56bc1c`. La 148 est **injoignable depuis le 23/12** : rien de ce qui suit n'y est déployé.

| Id | État | Preuve | Reste à faire |
|---|---|---|---|
| SEC-07, SEC-09, SEC-10, SEC-11, AM-7, AM-9 | DEPLOYED sur la 148 (`5628280`) | `RECETTE.md`, section du 22/12/2026 (`5628280`) | plafond de 20 échecs par compte entre adresses non prouvé ; SEC-10 sans valeur ; SEC-11 testé en local seulement |
| P0-17 (migrations sous PostgreSQL) | PARTIEL | `6c2d31d`, `d15eb57` : base vide, droits, aller-retour OK sur PostgreSQL 16 jetable | `makemigrations --check` sans argument reste à 1 (DB-04, décision humaine sur l'e-mail unique / utilisateur personnalisé) |
| P0-18 (sauvegarde chiffrée) | PARTIEL | `1bb8676`, `453d840` : chiffrement et restauration prouvés sur données synthétiques | rien de planifié ni installé sur la 148 ; RPO/RTO et stockage hors machine à décider ; fichiers téléversés non couverts |
| P0-09 (chiffres de la documentation) | IMPLEMENTED, réserve | `572ff80`, `50091e6` : test qui compare le fichier généré à l'introspection | ne couvre pas le texte libre des autres documents ; un premier lancement avait donné 16 échecs et 22 erreurs non expliqués |
| P0-16 (suite sous PostgreSQL) | EN COURS, non démontré | `124dd96` : défaut réel corrigé dans `abonnements/services.py` (`select_for_update`) | rapport de l'agent non livré ; nombres avant/après et ignorés non confirmés ; correctif non déployé |
| P0-08 (TEST-09, ordre aléatoire) | EN COURS, non démontré | `9785a60` : remise à zéro du cache `/readyz/`, script de garde | trois graines vertes non confirmées |

**Comptage P0 : 8 / 24 démontrés, inchangé.** Aucune tâche nouvelle n'est passée à FAIT sur preuve complète : P0-17 et P0-18 sont partielles, P0-16 et P0-08 n'ont pas de rapport. P0-09 serait la neuvième (9 / 24 = 37,5 %) si on l'accepte avec la réserve ci-dessus ; ce classement revient au rédacteur du suivi, il n'est pas appliqué ici.

Ouvert : réinitialisation des mots de passe des 19 comptes `@exemple.test` (demandée, exige une sauvegarde préalable et la 148 joignable) et fichier de comptes de test ; correctif `select_for_update` à déployer et à vérifier sur la 148 ; documents `08` et `09` non mis à jour pour ces points.
