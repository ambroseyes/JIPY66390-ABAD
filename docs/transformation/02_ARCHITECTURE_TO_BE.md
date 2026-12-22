# 02 — Architecture cible : décisions structurantes proposées

Date : 22/12/2026 · Branche `livraison/v2-premium` · état du dépôt lu : `3affcc0` (dernier commit de documentation), suite complète du 22/12/2026 sur `4695b5d`. Aucun code, test ni migration n'a été modifié pour écrire ce document.

Statuts : CONFIRMÉ, VÉRIFIÉ, À VÉRIFIER, BLOQUÉ, REPORTÉ, DÉCISION ATTENDUE. **PROPOSÉ** = proposition du rédacteur, non décidée. Chaque proposition cite sa source (fichier du dépôt ou identifiant d'audit). Rien ici n'est réalisé.

## 0. Rapport avec le document cible existant

La cible générale (monolithe modulaire, règles dans des services, isolation par mécanisme, rien de simulé, exclusions) est dans `docs/ARCHITECTURE_TO_BE.md` (24/11/2026) ; le détail technologique est dans `docs/architecture/`. **Ce document ne la recopie pas** : il ne traite que les décisions que l'audit du 22/12/2026 oblige à trancher. En cas d'écart de fait, `01_ARCHITECTURE_AS_IS.md` prévaut sur l'état décrit par `docs/ARCHITECTURE_TO_BE.md` ; en cas d'écart de principe, `docs/ARCHITECTURE_TO_BE.md` §1 et §5 restent la référence tant qu'une décision ci-dessous ne les amende pas.

Écarts de fait à connaître avant de lire `docs/ARCHITECTURE_TO_BE.md` (sources : `01` §6, `03`) :
- l'organisation/agence, les rôles et la piste d'audit que ce document présente comme « à introduire » (§3.1, §3.2) existent dans le code (`core/scope.py`, `core/autorisation.py`, `audit/`) ; la colonne `organisation` reste toutefois nullable (DB-10) ;
- `md_locative` n'est plus « sans écran » (5 196 lignes, 69 fichiers de tests l'importent) ;
- le Dockerfile, la CI et la journalisation existent (`01` §3 « Base de données »).

## 1. Cible retenue (rappel de ce qui est acquis, sans nouvelle décision)

| Principe | Source | Statut |
|---|---|---|
| Monolithe modulaire Django, un seul déploiement, pas de microservices | `docs/ARCHITECTURE_TO_BE.md` §1, §5 ; `01` §4 (réalité : monolithe modulaire sans frontière de dépendance) | **ACQUIS** (non remis en cause par l'audit) |
| Services propres dans les domaines récents (loyers, grand livre, abonnements, état des lieux, transformations de compte) | `01` §3 « Séparation lecture/écriture » | CONFIRMÉ |
| Argent en `Decimal`, atomicité et idempotence des écritures financières | `01` §3 ; `03` « Capacités transverses » | VÉRIFIÉ en lecture ; comportement PostgreSQL À VÉRIFIER |
| Isolation inter-agences par mécanisme (`core/scope.py`, balayage automatique) | `04` §3 ; `07` TEST-08 | VÉRIFIÉ (SQLite) ; lacunes listées en TEST-08 |

## 2. Décisions proposées

Format de chaque décision : constat (preuve) → proposition → alternative écartée et pourquoi → condition de clôture → statut.

### ARCH-D01 — Un sens de dépendance unique entre `core` et les applications `md_*`

- **Constat** : une composante fortement connexe de 14 applications ; 17 paires en cycle direct ; `core` est à la fois fondation (toutes les applications l'importent) et agrégateur (8 modules métier importés en haut de module par `core/recherche.py:14-22`, `relations.py:22-25`, `graphe.py:35-45`, `fiche_bien.py:18-20`, `qualite_donnees.py:16-20`, `maintenance.py:23`, `views_graphe.py:36`, `core/demo/*.py`). 10 imports tardifs servent de contournement de cycle (`01` §2 points 1 à 5). `md_locative` est un entonnoir : importé par 10 applications, il en importe 7 en retour (`01` §2 point 4).
- **Proposition (PROPOSÉ)** : `core` ne contient que ce dont toutes les applications ont besoin (agence, membres, rôles, portée, audit de base, pagination, immuabilité). Les modules transversaux qui lisent les applications métier (recherche, relations, graphe, fiche bien, qualité des données, maintenance, démo) sortent de `core` vers une couche située **au-dessus** des applications `md_*`. Sens autorisé : `md_*` → `core`, jamais `core` → `md_*`. Garde : un test d'AST du même type que le script d'audit de `01` (sans dépendance nouvelle) qui échoue si un import de haut de module va à contre-sens ; les 10 imports tardifs existants sont inventoriés dans une liste motivée, non étendue.
- **Alternative écartée 1 — ne rien déplacer, ajouter seulement la règle de lint** : écartée, parce que la règle échouerait immédiatement sur 8 modules de `core` ; elle ne ferait qu'ajouter une liste d'exceptions qui entérine le cycle.
- **Alternative écartée 2 — registre d'inversion (chaque `md_*` déclare ses fournisseurs de recherche/graphe dans `AppConfig.ready`)** : écartée à ce stade, parce qu'elle ajoute une indirection d'exécution là où un déplacement de fichiers suffit (KISS, règles de style globales de l'utilisateur (`rules/common/coding-style.md`, hors dépôt)) ; à reconsidérer si le déplacement ne suffit pas à supprimer les cycles `core ↔ md_*`.
- **Hors périmètre de cette décision** : le sens de dépendance entre `md_locative` et `md_GED`/`md_extranet`/`md_reg`/`md_travaux` doit être fixé import par import (HYPOTHÈSE : une partie se règle par référence de modèle par chaîne, déjà utilisée pour les clés étrangères, mais non établie ici).
- **Condition de clôture** : le test de garde passe sans autre exception que la liste des imports tardifs ; `01` §2 recompté : 0 paire `core ↔ md_*`.
- **Statut** : **DÉCISION ATTENDUE** — nom et emplacement de la couche supérieure (`03`, ligne `core`, « DÉCISION ATTENDUE sur l'emplacement »). Rapprochement : registre de dettes `ARCH-01`, `ARCH-02`, `ARCH-03`.

### ARCH-D02 — Couches `services` / `selectors` / `policies` : seulement là où un besoin est prouvé

- **Constat** : aucun fichier `selectors*`, `policies*`, `tasks*` (`01` §1, `03` « Séparation lecture/écriture : absent »). Des équivalents existent sous d'autres noms : `core/autorisation.py`, `core/scope.py`, `core/taches.py` (affichage, pas de file asynchrone). Les services d'écriture isolés existent déjà là où l'écriture est sensible (`md_locative/reglements.py`, `md_cptable/grand_livre.py`, `abonnements/paiement.py`). Les domaines anciens recopient des CRUD : `md_cptable/views.py` 1 021 lignes (seul fichier > 800), `md_finance/views.py` 286 lignes, `md_travaux/views.py` 131 lignes ; l'emplacement de la logique métier dans ces vues est **À VÉRIFIER** (`01` §3). Aucun N+1 n'est prouvé ; il est « probable » sur `md_etat_lieu/templates/md_etat_lieu/detail.html:9`, À VÉRIFIER par `assertNumQueries` (DB-08).
- **Proposition (PROPOSÉ)** : introduire une couche seulement quand l'un de ces critères est rempli et cité dans la demande de changement :
  1. `services` : une écriture financière ou juridiquement signifiante, ou une règle utilisée par au moins deux vues ou deux applications, ou un fichier de vues dépassant 800 lignes (règles de style globales de l'utilisateur (`rules/common/coding-style.md`, hors dépôt)). Premier cas prouvé : `md_cptable/views.py`.
  2. `selectors` : une requête de lecture partagée dont un `assertNumQueries` démontre un coût (DB-08) ; aucun cas prouvé aujourd'hui, donc **rien à créer maintenant**.
  3. `policies` : non introduite ; `core/autorisation.py` joue ce rôle. SEC-16 demande un décorateur explicite sur chaque vue destructive, ce qui est une règle de vue, pas une couche.
  4. `tasks` : non introduite ; aucun besoin d'asynchrone n'est prouvé (SEC-02 a été traité par égalisation du hachage, `50f2ec1`, non par une file).
- **Alternative écartée — imposer les trois couches à toutes les applications** : écartée (YAGNI, règles de style globales de l'utilisateur (`rules/common/coding-style.md`, hors dépôt) ; `docs/ARCHITECTURE_TO_BE.md` §5 « pas de réécriture des modules qui marchent ») ; elle réécrirait des modules testés (`md_reg`, `md_GED`) sans besoin démontré.
- **Condition de clôture** : `docs/ARCHITECTURE_TO_BE.md:12` (« une couche `services` par domaine ») est amendé pour dire « là où le critère ci-dessus est rempli » ; `md_cptable/views.py` est sous 800 lignes.
- **Statut** : **DÉCISION ATTENDUE** (amendement de la cible, `03` ligne « Séparation lecture/écriture »). Rapprochement : `ARCH-05`, `ARCH-06`.

### ARCH-D03 — Grand livre : à brancher aux règlements, mais pas avant la validation comptable

- **Constat (CONFIRMÉ)** : `passer_ecriture`, `extourner`, `ouvrir_periode`, `cloturer_periode` n'ont aucun appelant de production ; les vues du grand livre sont en lecture seule ; les règlements de loyer n'écrivent pas au grand livre (`01` §3, DB-01). L'historique comptable réellement affiché reste `OPERATION_DIVERSE`, modifiable et supprimable (DB-02). Le plan comptable et les règles de clôture sont « à valider par un professionnel » (D-FIN-1) ; le traitement des fonds mandants n'est pas implémenté (D-FIN-2) ; la clôture est irréversible (D-FIN-4).
- **Proposition (PROPOSÉ)** : en deux temps.
  1. **Maintenant, sans écriture irréversible** : documenter que le grand livre est une capacité en lecture seule non alimentée (corriger `docs/DATA_QUALITY.md`, DB-14) et ne pas présenter la comptabilité comme complète (`03` ligne `md_cptable`, « illusion de complétude »). Verrouiller en lecture `OPERATION_DIVERSE` ou prévoir sa migration (DB-02) ; PROTECT à la place de CASCADE sur les clés financières (DB-03).
  2. **Après validation du plan comptable et du compte mandant (D-FIN-1, D-FIN-2)** : `enregistrer_reglement` appelle `passer_ecriture` dans la **même** transaction ; l'annulation d'un règlement crée l'extourne ; déclencheurs PostgreSQL « ajout seul » sur `EcritureComptable`, `LigneEcriture`, `MouvementLoyer` (DB-15, modèle `audit/migrations/0004`).
- **Alternative écartée — brancher tout de suite avec un plan comptable provisoire** : écartée, parce que l'écriture est immuable, la période se clôture de façon irréversible et la seule correction est l'extourne (`01` §3, DB-01) : on figerait dans des écritures non reprenables des comptes que personne de compétent n'a validés.
- **Alternative écartée — supprimer le grand livre** : écartée, parce que le service est testé (`tests/test_grand_livre.py`), équilibré en `Decimal`, idempotent (`01` §3), et que D-FIN-3 en dépend.
- **Condition de clôture** (DB-01) : un règlement de loyer crée une écriture équilibrée ; son annulation crée l'extourne ; `balance()` égale la somme des `MouvementLoyer` ; un `UPDATE` SQL brut sur ces trois tables est refusé sous PostgreSQL.
- **Statut** : **DÉCISION ATTENDUE** (périmètre comptable) ; **BLOQUÉ** pour le temps 2 (validation expert-comptable : `docs/architecture/FICHE_VALIDATION_EXPERT_COMPTABLE.md`, non obtenue, `docs/DETTES_TECHNIQUES.md`). Rapprochement : DB-01, DB-02, DB-03, DB-14, DB-15, D-FIN-1 à D-FIN-5.

### ARCH-D04 — `md_syndic` et `md_transaction` : aucun développement avant validation du périmètre

- **Constat (CONFIRMÉ)** : `md_syndic` = 2 modèles à un champ `name`, ni agence ni `user`, non routée, 0 test ; `md_transaction` = coquille sans modèle ni migration, non routée, 0 test (`01` §1, `03`). Le seul usage fonctionnel est une clé étrangère vers `FICHE_COPROPRIETE` depuis `md_GED/models.py:75` (RESTRICT), `md_finance/models.py:57` (**CASCADE**, nullable) et `md_travaux/models.py:78`. `docs/livraison/dettes/L3-gerance.md` (D-L3-06) parle d'« un seul modèle » : le code en a deux (`01` §6).
- **Proposition (PROPOSÉ)** : (a) ne développer ni l'un ni l'autre avant validation écrite du périmètre ; (b) ne pas les présenter comme fonctionnalités ; (c) corriger la dépendance latente : `md_finance/models.py:57` CASCADE → RESTRICT ou SET_NULL par migration (DB-03, `03` ligne `md_finance`) ; (d) corriger D-L3-06 dans la source ; (e) si la copropriété est seulement « référencée » et non gérée, geler le modèle et durcir les clés ; si elle est gérée, lui donner une agence (`RattacheAUneAgence`) avant tout écran, sans quoi elle échapperait à l'isolation.
- **Alternative écartée 1 — développer maintenant** : écartée par le mandat (`XXL-Lockimmo_Mission_Claude_Code_V2.md` §1 : fonction métier manquante → développer la partie indépendante, décrire la preuve manquante) et par `docs/ARCHITECTURE_TO_BE.md` §5 (modules gelés).
- **Alternative écartée 2 — supprimer les deux applications** : écartée tant que trois applications dépendent du schéma de `md_syndic` ; la suppression exige une analyse d'impact et une migration (`docs/TRANSFORMATION_MASTER_PLAN.md` §4 règle 6).
- **Statut** : **DÉCISION ATTENDUE** (D-L3-06, D-L3-07 : copropriété gérée ou seulement référencée ? vente/location, lien avec `md_reg`, honoraires ?). Rapprochement : `ARCH-04`.

### ARCH-D05 — Sauvegardes : exploitation à construire sur l'outillage existant

- **Constat (CONFIRMÉ)** : `scripts/backup.sh`, `restore.sh`, `restore_drill.py` existent et ont été exercés (73 tables, 386 lignes) avant l'état actuel de 102 modèles ; ni planification, ni chiffrement, ni copie hors site, RPO/RTO non fixés, `private_media` et `media` hors `DATA_DIR` non couverts, empreinte stockée à côté du dump (DB-13 ; `docs/ops/SAUVEGARDE.md`). `deploy/` ne contient que `demo/` et `local/`. Une sauvegarde manuelle de la base a bien été prise avant chaque déploiement du 22/12/2026 (`docs/livraison/RAPPORT_INTERVENTION_2026-12-22.md` §1, ligne 2).
- **Proposition (PROPOSÉ)** : tâche quotidienne chiffrée avec copie hors site dans l'UE ; rejeu de `restore_drill` sur PostgreSQL 16 après chaque migration ; inclure les fichiers privés ; objectifs RPO 24 h puis 1 h et RTO 4 h tels qu'adoptés comme **cibles** en D-SAAS-4 (non validés par un exploitant) ; sauvegarde obligatoire avant `migrate` en recette (DB-11).
- **Alternative écartée — archivage continu WAL / restauration à un instant (PITR) dès maintenant** : écartée à ce stade, parce que D-SAAS-4 prévoit RPO 24 h puis 1 h (le PITR n'est nécessaire qu'à la seconde étape), qu'il ajoute une exploitation permanente, et que le budget cité est 300 €/mois (`docs/TRANSFORMATION_MASTER_PLAN.md` §2, REQ-DEC-23).
- **Condition de clôture** (DB-13) : restauration chronométrée sous le RTO ; comptes de lignes identiques ; déclencheurs d'audit présents.
- **Statut** : **DÉCISION ATTENDUE** (destination hors site, gestion de la clé de chiffrement, coût) ; D-SAAS-4 reste « Rien n'est automatisé ».

### ARCH-D06 — PostgreSQL 16 comme base de référence pour les tests et la recette

- **Constat** : la suite complète n'a jamais été exécutée sur PostgreSQL (`docs/livraison/AVANCEMENT.md`, `RECETTE.md` « Non prouvé » ; TEST-02). SQLite masque des écarts : `select_for_update` sans effet, `icontains` ASCII seulement, contraintes écrites pour le moteur de test (DB-07, DB-09). 19 tests de concurrence réelle sont ignorés sous SQLite (TEST-02) ; le total de 24 ignorés est celui de la suite du 22/12/2026. La CI distante n'a jamais démarré (D-GOV-5). Le serveur de recette utilise un service `db` PostgreSQL (`deploy/local/docker-compose.yml`, cité par `04` SEC-01 ; version non relevée dans cette mission).
- **Proposition (PROPOSÉ)** : PostgreSQL 16 = base de référence (suite complète, concurrence, migrations depuis une base vide) ; SQLite reste un confort de développement. Obtenir d'abord **une** exécution verte sur PostgreSQL, archivée, puis rendre le job `tests-postgresql` bloquant (QA-3). Corriger en même temps le monkeypatch de `auth.User` (DB-04) : `makemigrations --check` sans argument doit sortir à 0 ; unicité de l'adresse e-mail en base par contrainte insensible à la casse via migration propre (DB-04, D-P1-07).
- **Alternative écartée — rester sur SQLite pour la suite et se fier à la production** : écartée, parce qu'elle laisse non prouvés les verrous de ligne, la numérotation comptable et les 19 tests de concurrence (DB-07, DB-09, TEST-02).
- **Alternative écartée — remplacer `auth.User` par un modèle personnalisé** : citée par DB-04 comme première correction ; **non retenue comme proposition** parce que changer `AUTH_USER_MODEL` sur un projet à 113 migrations est une opération lourde et risquée (HYPOTHÈSE du rédacteur, non mesurée). La contrainte `Lower(username)` par migration propre est l'autre option listée par DB-04.
- **Condition de clôture** : sortie de `manage.py test tests` sous PostgreSQL, 0 échec, ignorés ≤ 3 ; `migrate` sur base vide puis `makemigrations --check` code 0 (TEST-02, DB-12, DB-04).
- **Statut** : **DÉCISION ATTENDUE** (base de référence ; choix du correctif de DB-04 ; unicité e-mail D-P1-07, déjà « DEFERRED, DÉCISION »).

### ARCH-D07 — Observabilité : consolider l'existant avant d'ajouter un outil

- **Constat** : `LOGGING` défini (`src/settings.py:289`) ; `/healthz`, `/readyz`, `/metrics` fermé sans jeton (`04` §3) ; journal d'audit en ajout seul ; journalisation applicative par nom de route, pas par chemin (`core/observabilite.py`, SEC-06). Les journaux d'accès gunicorn consignent la ligne de requête complète, donc les jetons de portail et d'invitation (SEC-06, CONFIRMÉ). Métriques par processus (D-SAAS-9). Traces distribuées et collecte centralisée : non implémentées ; cible adoptée = Sentry pour les erreurs, Grafana pour les métriques (D-SAAS-3).
- **Proposition (PROPOSÉ)** : (1) d'abord SEC-06 : format d'accès gunicorn sans chemin ni paramètres, ou journal d'accès côté proxy avec filtre ; (2) ensuite seulement un collecteur d'erreurs, à choisir ; toute donnée envoyée à un service externe est publiée hors du dépôt : vérifier l'absence de données personnelles dans les événements avant activation (règles de sécurité globales (hors dépôt), RGPD, hébergement UE).
- **Alternative écartée — traces distribuées (OpenTelemetry)** : écartée, parce qu'il n'y a qu'un processus applicatif et une base ; le gain d'une trace inter-services est nul tant que le monolithe reste unique (`docs/ARCHITECTURE_TO_BE.md` §1) ; D-SAAS-3 retient Sentry et Grafana.
- **Statut** : (1) PROPOSÉ, sans décision humaine requise au-delà de la revue ; (2) **DÉCISION ATTENDUE** (compte et DSN requis, D-SAAS-3).

### ARCH-D08 — Périmètre HTTP : en-têtes, cache, journaux (configuration du proxy)

- **Constat (CONFIRMÉ)** : HSTS absent (`security.W004`, `DJANGO_HSTS_SECONDS: "0"` dans le compose local), pas de `Content-Security-Policy` ni de `Permissions-Policy`, pas de `Cache-Control: no-store` sur les pages authentifiées (SEC-04, SEC-05, UX-18).
- **Proposition (PROPOSÉ)** : HSTS en montée progressive (`3600` puis plus) ; CSP d'abord en `Content-Security-Policy-Report-Only` après inventaire des scripts et styles en ligne des gabarits ; `Permissions-Policy` restrictive ; middleware `Cache-Control: no-store, private` pour les réponses authentifiées hors `/static/` (SEC-04, SEC-05).
- **Alternative écartée — CSP stricte d'emblée** : écartée, parce que des `style=` en ligne existent (UX-13) et que des gabarits hérités hors charte subsistent (UX-09) : une CSP bloquante casserait le rendu sans qu'aucun navigateur n'ait été disponible pour le vérifier (`06` en-tête).
- **Statut** : **DÉCISION ATTENDUE** limitée à la durée HSTS (engagement difficile à défaire vis-à-vis des navigateurs) ; le reste est PROPOSÉ.

### ARCH-D09 — Isolation inter-agences : rendre l'agence obligatoire et trancher l'annuaire des prestataires

- **Constat** : aucun IDOR exploitable trouvé par lecture (`04` §3), balayage automatique de 308 routes à paramètres et 219 sans paramètre (TEST-08), mais : `RattacheAUneAgence.organisation` est `null=True` partout, une fiche sans agence échappe à `fiches_de_l_agence` (DB-10) ; `FICHE_FOURNISSEUR` est lisible hors agence par identifiant, nom seulement (SEC-12) ; `md_extranet` : accès par identifiant non relu (`03`).
- **Proposition (PROPOSÉ)** : `COUNT(*) WHERE organisation_id IS NULL` sur la recette PostgreSQL ; si 0, passer à `null=False` par migration réversible (DB-10) ; résoudre `fournisseur` par `fournisseurs_de_l_agence(request.user)` (SEC-12) ; étendre le balayage aux POST sans paramètre et aux rôles en lecture seule (TEST-08).
- **Alternative écartée — corriger l'isolation par un filtre automatique de manager** : non évaluée dans les sources ; ne pas la prétendre écartée sur preuve. La cible existante (`docs/ARCHITECTURE_TO_BE.md` §3.1, QuerySet ne livrant que `pour(request)`) est déjà un mécanisme comparable ; le balayage prouve l'état actuel (`core/scope.py`).
- **Statut** : **DÉCISION ATTENDUE** (annuaire de prestataires global par conception ou propre à l'agence, SEC-12 ; D-IAM-3 reste « ouverte, décision requise » dans `docs/DETTES_TECHNIQUES.md`).

## 3. Récapitulatif des décisions engageant l'humain

| Décision | Ce qui est demandé | Bloque |
|---|---|---|
| ARCH-D01 | emplacement de la couche supérieure à `core` | CH-24 du suivi |
| ARCH-D02 | amender la cible `docs/ARCHITECTURE_TO_BE.md:12` | découpage de `md_cptable/views.py` |
| ARCH-D03 | périmètre comptable ; validation du plan comptable et du compte mandant | liaison règlement → écriture |
| ARCH-D04 | copropriété gérée ou référencée ; périmètre transaction | tout développement syndic/transaction |
| ARCH-D05 | destination hors site, clé de chiffrement, coût | exploitation des sauvegardes |
| ARCH-D06 | PostgreSQL 16 de référence ; correctif de `auth.User` ; unicité e-mail | job bloquant, migration d'unicité |
| ARCH-D07 | outil de collecte d'erreurs | observabilité externe |
| ARCH-D08 | durée HSTS | en-têtes |
| ARCH-D09 | annuaire des prestataires | SEC-12 |

## 4. Limites

Aucune de ces propositions n'a été essayée. Le comportement sous PostgreSQL, le rendu navigateur, la couverture globale et les N+1 restent À VÉRIFIER (`01` §7, `04`, `05` §4, `06` §11, `07` §6). Le code déployé sur le serveur de recette est `574497b` (`docs/livraison/AVANCEMENT.md`) : les décisions ci-dessus portent sur le dépôt, non sur le serveur.
