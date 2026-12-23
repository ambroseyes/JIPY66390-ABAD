# 08 — Isolation des données par agence en base : PostgreSQL Row-Level Security (SEC-04, volet base)

Périmètre : seconde barrière dans la BASE, sous les vérifications applicatives (`core.scope`, qui restent en place et ne sont pas modifiées ici). Hors périmètre : vues, exports, caches, tâches (autre agent).
Date : 2026-12-23. Base de travail : `securite/secure-by-design` @ 45b1c07. Registre CSV : `matrices/rls_vulnerabilities.csv`.

## 1. Synthèse honnête

| Question | Réponse |
|---|---|
| RLS est-il en service ? | **Non, volontairement.** `RLS_ENABLED` est `false` par défaut ; la migration pose les politiques mais n'active rien. Aucun comportement ne change au prochain déploiement. |
| Que protège le premier lot ? | **Une seule table** : `comptes_proprieteorganisation` (qui est propriétaire d'une agence). C'est la seule table à agence NON nulle dont tous les chemins d'accès (lecture, écriture) restent dans l'agence active, vérifiés dans le code. |
| Et les baux, locataires, propriétaires, écritures ? | **Non couverts.** Chaque table est classée dans `isolation_rls/registre.py` avec la raison du blocage (§3). Le mécanisme pour les fiches à agence nullable est écrit et prouvé sur `md_locative_fiche_locataire_locat` en essai, mais n'est pas activable sans refonte (portail à jeton, tâches, clôtures). |
| Qu'est-ce qui est prouvé ? | Sous PostgreSQL 16 jetable, rôle d'exécution non propriétaire : SELECT/INSERT/UPDATE/DELETE inter-agences refusés en SQL brut ; pas de fuite entre deux requêtes d'une connexion réutilisée ; aucune ligne sans contexte ; le propriétaire de la table est contenu par FORCE ; le rôle d'exécution ne peut pas défaire la protection ; migration réversible. |
| Qu'est-ce qui n'est PAS prouvé ? | §9. Notamment : aucun essai sur la base du serveur 148 (injoignable) ; la suite complète sous RLS activé n'a pas été lancée ; la restauration d'une sauvegarde sous RLS ; la charge. |

## 2. Cartographie (48 tables portent une colonne d'agence)

Source : introspection des modèles Django (`apps.get_models()`, clé étrangère vers `core.Organisation`), complétée par la lecture des chemins d'accès. La garde `tests/test_rls_contexte.py::RegistreTests` fait échouer la suite si une table à colonne d'agence n'a pas de décision dans le registre (deny by default pour les futures tables).

| Classe | Tables | Décision |
|---|---|---|
| Agence NOT NULL, chemins dans l'agence active | `comptes_proprieteorganisation` | **Lot 1** (politique créée ; activation par réglage) |
| Agence NOT NULL, hors lot 1 (6 des 11 `CANDIDATES`) | `comptes_profilprofessionnel`, `core_reglageautonomie`, `core_tache`, `core_evenementmetier`, `comptes_evenementcompte`, `abonnements_abonnement` | Politique prête, **non activée** : voir raisons ci-dessous |
| Agence NULLABLE avec auteur (`user_id`), 5 tables candidates | `md_cptable_ecriturecomptable`, `md_locative_fiche_locataire_locat`, `md_locative_fiche_proprietaire_locat`, `md_locative_fiche_contrat_bail_locat`, `md_GED_fiche_document` | Forme `AGENCE_OU_AUTEUR` prouvée, **non activée** |
| Hors registre de politique (36 tables) | amorçage (`core_membre`, `core_invitation`), rôles système (`core_roledefini`), acceptations juridiques, fiches nullables restantes, référentiels sans auteur, tables du portail (`md_locative_accesexterne`, `…_extranet`, `entreelocataire`, `depotbail`…) | **Bloqué : refonte** (raison par table dans `registre.NON_COUVERTES`) |

Raisons qui interdisent d'activer une table sans changer du code applicatif (vérifiées dans le code, pas supposées) :

1. **Amorçage** : `core_membre` est lue pour DÉTERMINER l'agence (`core/agence_active.py`) avant qu'un contexte existe. Une politique dessus rendrait la connexion impossible. Idem `core_invitation` (jeton d'invitation d'un compte sans agence).
2. **Portail à jeton anonyme** (`md_locative/portail.py`, `views_portail.py`) : le jeton retrouve une ligne `AccesExterne` SANS agence connue, puis lit baux, parties et documents de `acces.organisation`. Il faut une recherche de jeton hors RLS (fonction `SECURITY DEFINER` à concevoir) puis `contexte_agence(acces.organisation_id)`.
3. **Tâches et lots inter-agences** : `distribuer_evenements` lit les événements de toutes les agences ; `niveau_effectif` lit `core_reglageautonomie` par agence. Sans contexte, RLS renvoie zéro ligne et le code retombe sur un DÉFAUT (autonomie par défaut au lieu du réglage plus strict) : l'activation sans pose du contexte technique dégraderait silencieusement une règle de sécurité. Le point d'entrée (`executer_taches`, `distribuer_evenements`) doit poser `contexte_technique()` d'abord.
4. **Écritures pour une autre agence que l'agence active** : `comptes/transformations/personnel_pro.py` crée une NOUVELLE agence puis y écrit le profil ; le rattachement par invitation écrit `EvenementCompte` pour l'agence cible. Il faut `contexte_agence(nouvelle)` autour de ces écritures.
5. **Agence nullable** : `organisation_id` est NULL dans les fiches historiques ; la règle applicative `Q(user=user, organisation__isnull=True)` est reproduite par la forme `AGENCE_OU_AUTEUR`, mais 4 tables nullables n'ont pas de colonne auteur (référentiels) : leurs lignes sans agence deviendraient invisibles pour tous.
6. **Inscription anonyme** (`souscrire_essai`) et décisions d'exploitation sur `abonnements_abonnement` : agence nouvelle ou toutes les agences.

## 3. Conception

- **Contexte** : trois paramètres de TRANSACTION (`set_config(nom, valeur, true)`) — `app.organisation_id`, `app.user_id`, `app.technique` — lus par trois fonctions SQL `STABLE` (`rls_organisation_courante`, `rls_utilisateur_courant`, `rls_acces_technique`). Jamais de contexte de session : il disparaît au COMMIT/ROLLBACK, donc une connexion persistante (`CONN_MAX_AGE=60`) ne peut rien hériter. Poser un contexte hors transaction est refusé (`ContexteRLSError`) : en auto-commit il s'évanouirait aussitôt.
- **Fail secure** : absent, vide, non numérique ou injecté (`1 OR 1=1`) → `NULL` → aucune ligne ; le drapeau technique doit valoir exactement `on`.
- **Politiques** : quatre par table (`rls_select`, `rls_insert`, `rls_update` avec `WITH CHECK`, `rls_delete`), `ENABLE` + `FORCE ROW LEVEL SECURITY`. Forme `AGENCE` : `organisation_id = ctx OR technique`. Forme `AGENCE_OU_AUTEUR` : `organisation_id = ctx OR (organisation_id IS NULL AND user_id = ctx_user) OR technique`.
- **Rôles** : propriétaire du schéma = rôle de migration (`abad_owner` en recette) ; rôle d'exécution `abad_run` non propriétaire, ni SUPERUSER, ni BYPASSRLS, ni CREATEROLE/CREATEDB (vérifié par test). `scripts/postgresql_roles.sql` n'est pas modifié : ses `GRANT` DML suffisent ; RLS filtre en dessous.
- **Contexte technique** (tâches asynchrones, exploitation) : `isolation_rls.contexte.contexte_technique()`, explicite, à n'appeler que depuis un point d'entrée de tâche ou de commande, jamais depuis une vue. Non branché aujourd'hui (voir §2.3) : il ne le sera qu'en même temps que l'activation des tables concernées. L'administration Django `/admin/` n'a PAS de privilège technique : elle voit l'agence active de l'agent connecté.
- **Middleware** `isolation_rls.middleware.ContexteRLSMiddleware`, placé après `AgenceActiveMiddleware` : si `RLS_ENABLED` et PostgreSQL, la requête s'exécute dans une transaction (comme `ATOMIC_REQUESTS`), le contexte `(agence active, compte)` est posé, un statut 5xx annule la transaction. Anonyme ou sans agence : contexte vide.
- **Réglage** `DJANGO_RLS_ENABLED` (`settings.RLS_ENABLED`, `false` par défaut). **Contrôle système** `isolation_rls.E001` (tables protégées mais réglage coupé : l'application ne verrait rien) et `W001` (réglage actif, tables non protégées) via `manage.py check --database default`.

## 4. Implémentation (fichiers)

- `isolation_rls/` (nouvelle application sans modèle) : `registre.py`, `sql.py`, `contexte.py`, `middleware.py`, `controles.py`, `management/commands/rls.py`, `migrations/0001_politiques_lot_1.py`.
- Migration : PostgreSQL seulement (no-op sous SQLite). Crée les fonctions et les politiques ; n'active (`ENABLE`+`FORCE`) que si `RLS_ENABLED` est vrai au moment de `migrate`. Inverse : désactive, supprime politiques puis fonctions. Aucune donnée supprimée.
- Fichiers partagés modifiés (minimum, à relire) : `src/settings.py` (application, middleware, `RLS_ENABLED`), `scripts/ci.sh` (`isolation_rls` dans `APPS`), `pyproject.toml` (`isolation_rls` dans `source` de la couverture : un test du contrat CI impose l'égalité). Nouveau : `scripts/rls_postgresql.sh`.

## 5. Mise en service et retour arrière (à valider en recette, pas fait)

1. Sauvegarde : créer un rôle de sauvegarde `BYPASSRLS` en lecture seule (RLS-05) ; sans lui `pg_dump` ÉCHOUE sur les tables protégées (échec bruyant, prouvé).
2. Déployer avec `DJANGO_RLS_ENABLED=true` : les requêtes posent le contexte, rien n'est encore protégé.
3. `python manage.py rls activer` (rôle PROPRIÉTAIRE ; refuse si le réglage est coupé), puis `manage.py check --database default` et `rls statut`.
4. Recette de la page « Organisation » (`/compte/organisation/`) : le propriétaire explicite voit « Transférer la propriété ».
5. Retour arrière : `rls desactiver`, PUIS `DJANGO_RLS_ENABLED=false`. Dans l'ordre inverse l'application ne verrait plus la ligne (repli silencieux sur le plus ancien gérant, prouvé par `test_a_missing_context_would_hide_the_row_control`).

## 6. Preuves (RED puis GREEN)

- **RED 1** (`scripts/rls_postgresql.sh`, paquetage et réglages retirés) : `ModuleNotFoundError: No module named 'isolation_rls'`, 3 erreurs d'import (journal `scratchpad/rls_red.log`).
- **RED 2, le défaut lui-même** : `SansActivationTests.test_without_rls_the_runtime_role_reads_every_agency_the_defect` — sans RLS, un contexte d'agence A posé dans la session du rôle d'exécution n'empêche pas de lire B en SQL brut : les deux agences sont visibles. Ce test reste vert comme contrôle de sensibilité de l'état « RLS non activé ».
- **Contrôles de sensibilité** (le test échouerait si la protection manquait) : `test_without_force_the_owner_would_see_everything_control` (ENABLE sans FORCE : le propriétaire lit tout) ; `test_a_session_level_context_would_leak_…` (contexte de session : la connexion réutilisée verrait l'agence précédente) ; `test_a_missing_context_would_hide_the_row_control`.
- **GREEN** : `sh scripts/rls_postgresql.sh` (instance 127.0.0.1:55440, `trust`, détruite à la sortie) → 46 tests RLS OK, 2 sautés (propres à SQLite), code 0 ; mêmes modules + voisins (comptes, agence active, agences multiples, abonnements, périmètre, scope, rôles, concurrence d'agence, contrat CI, migrations comptes ; 290 tests) → OK sous PostgreSQL (290 tests, code 0) ; sous SQLite 290 tests, OK, 48 sautés (PostgreSQL seulement).

| Exigence | Test |
|---|---|
| SELECT inter-agences | `test_select_is_limited_to_the_context_agency` |
| INSERT inter-agences (SQLSTATE 42501) | `test_insert_for_another_agency_is_refused_by_the_database`, `test_insert_without_context_is_refused` |
| UPDATE inter-agences (0 ligne ; déplacer sa ligne vers une autre agence refusé) | `test_update_of_another_agency_row_matches_nothing`, `test_moving_an_own_row_to_another_agency_is_refused` |
| DELETE inter-agences (0 ligne, ligne intacte vérifiée en contexte technique) | `test_delete_of_another_agency_row_matches_nothing` |
| Connexion réutilisée | `test_a_reused_connection_leaks_nothing_between_requests` |
| Aucun contexte = aucune ligne ; valeurs illisibles | `test_without_context_the_runtime_role_sees_no_row`, `test_unreadable_context_values_give_no_row`, `test_technical_flag_must_be_exactly_on` |
| Propriétaire soumis à FORCE | `test_the_table_owner_is_subject_to_the_policies` |
| Rôle d'exécution : ni propriétaire, ni super-utilisateur, ni BYPASSRLS ; ne peut ni désactiver RLS, ni remplacer une fonction, ni se donner BYPASSRLS ; `SET row_security=off` ne l'élargit pas | `test_runtime_role_is_not_owner_superuser_nor_bypassrls`, `test_runtime_role_cannot_disable_or_alter_the_protection`, `test_row_security_off_never_widens_access` |
| Bout en bout par le middleware ; requête ORM sans filtre ; écriture ORM vers une autre agence refusée | `tests/test_rls_requetes.py::MiddlewareDeBoutEnBoutTests` |
| Forme agence-ou-auteur (fiche orpheline privée à son auteur) | `tests/test_rls_requetes.py::FormeAgenceOuAuteurTests` |
| Migration réversible, activation décidée par `RLS_ENABLED` | `MigrationReversibleTests` |
| Commande et contrôle système | `CommandeEtControleTests` |
| Sauvegarde : `pg_dump` échoue au lieu d'être vide | `test_a_backup_by_a_role_without_bypassrls_fails_instead_of_being_empty` |
| Aucun contexte de session dans le code ; aucun BYPASSRLS ni SUPERUSER | `GardesDuPaquetageTests` |

Administrateur/gestionnaire A et B : les « utilisateurs » sont les gérants de deux agences (rôle gérant, comptes distincts) ; la distinction administrateur/gestionnaire de l'application n'agit pas au niveau de la base : RLS isole par agence, quel que soit le rôle dans l'agence.

## 7. Fiches de vulnérabilité

Format : identifiant · composant · fichier · criticité · preuve initiale assainie · impact · cause racine · correction · fichiers · test · résultat · risque résiduel · statut. Toutes les données de test sont synthétiques (comptes `rls_*` à suffixe aléatoire, instance jetable).

### RLS-01 — Aucune barrière en base entre les agences
- Composant : PostgreSQL, table `comptes_proprieteorganisation`. Fichiers : `isolation_rls/sql.py`, `migrations/0001_politiques_lot_1.py`. Criticité : Haute.
- Preuve initiale : en SQL brut sous le rôle d'exécution, avec le contexte d'agence A posé, `SELECT organisation_id FROM comptes_proprieteorganisation` renvoie les lignes de A ET de B (test `…reads_every_agency_the_defect`).
- Impact : un filtre d'agence oublié ou contourné dans le code (IDOR, nouvelle vue) expose ou modifie les données d'une autre agence sans que la base s'y oppose.
- Cause racine : l'isolation n'existe que dans l'application (`core.scope`) ; le rôle d'exécution a `SELECT/INSERT/UPDATE/DELETE` sur toutes les lignes.
- Correction : politiques RLS SELECT/INSERT/UPDATE/DELETE, `ENABLE`+`FORCE`, contexte transactionnel.
- Test ajouté : `IsolationParLaBaseTests` (19 tests), `MiddlewareDeBoutEnBoutTests`. Résultat : RED (module absent) puis GREEN, 46 OK sous PostgreSQL 16.
- Risque résiduel : une table seulement ; activation coupée par défaut ; les 47 autres tables à colonne d'agence ne sont pas protégées (RLS-06).
- Statut : **FIXED AND VERIFIED** pour la table du lot 1 et le mécanisme, **sous réserve d'activation** (réglage coupé, recette à faire). Pour l'ensemble des tables : voir RLS-06.

### RLS-02 — Fuite de contexte entre requêtes sur connexion persistante
- Composant : contexte (`isolation_rls/contexte.py`, `middleware.py`). Criticité : Haute (défaut de CONCEPTION évité, `CONN_MAX_AGE=60`).
- Preuve : contrôle de sensibilité `test_a_session_level_context_would_leak_…` : avec `set_config(…, false)` la requête suivante voit l'agence précédente.
- Cause : un contexte de session persiste avec la connexion. Correction : `set_config(…, true)` uniquement, refus hors transaction, retombée à vide après COMMIT/ROLLBACK, garde de code interdisant `false` et `SET` de session (`GardesDuPaquetageTests`).
- Tests : `test_a_reused_connection_leaks_nothing_between_requests` (commit puis requête sans contexte : 0 ligne ; rollback : valeurs vides), `ContexteTransactionnelTests`. Résultat : GREEN.
- Risque résiduel : une réponse en flux qui lit la base après le retour du middleware s'exécute sans contexte (aucune ligne : sûr mais fonctionnellement cassé) ; à inventorier avant d'étendre le lot.
- Statut : **FIXED AND VERIFIED**.

### RLS-03 — Le propriétaire de la table échappe aux politiques
- Preuve : `test_without_force_the_owner_would_see_everything_control` : avec `ENABLE` seul, le propriétaire lit toutes les lignes. Correction : `FORCE ROW LEVEL SECURITY`. Test : `test_the_table_owner_is_subject_to_the_policies`. Résultat : GREEN.
- Risque résiduel : un SUPERUSER ou un rôle BYPASSRLS ignore toujours RLS (propre à PostgreSQL) ; le rôle d'exécution n'en est pas un (vérifié) ; les migrations de données futures qui lisent ces tables en propriétaire doivent poser `contexte_technique()`.
- Statut : **FIXED AND VERIFIED**.

### RLS-04 — Absence de contexte
- Composant : fonctions `rls_*`. Correction : toute valeur absente, vide ou non numérique donne `NULL`, donc aucune ligne ; INSERT sans contexte refusé. Tests : `test_without_context_the_runtime_role_sees_no_row`, `test_unreadable_context_values_give_no_row` (7 valeurs dont `1 OR 1=1`), `test_technical_flag_must_be_exactly_on`. Résultat : GREEN.
- Risque résiduel : le contexte est une simple valeur de transaction. Du code qui exécute du SQL arbitraire sous le rôle d'exécution (injection SQL) peut poser `app.organisation_id` à sa guise : RLS protège contre un défaut applicatif, PAS contre une injection SQL. Défense complémentaire à garder : requêtes paramétrées (revues séparément).
- Statut : **FIXED AND VERIFIED** (dans ces limites).

### RLS-05 — Sauvegarde d'une base protégée
- Composant : `scripts/sauvegarde.sh`, `scripts/backup.sh` (non modifiés). Criticité : Haute (risque d'exploitation).
- Preuve : `pg_dump` (qui force `row_security=off`) par un rôle sans BYPASSRLS ÉCHOUE (« query would be affected by row-level security policy ») : pas de sauvegarde silencieusement vide. Test : `test_a_backup_by_a_role_without_bypassrls_fails_instead_of_being_empty`.
- Correction : aucune dans le code ; prérequis d'exploitation (§5.1). Restauration sous RLS non rejouée.
- Statut : **PARTIALLY FIXED** (échec bruyant prouvé ; création du rôle de sauvegarde = décision humaine).

### RLS-06 — Tables sensibles sans politique
- Composant : 47 tables à colonne d'agence hors lot 1 (baux, locataires, propriétaires, écritures, documents, tâches…). Criticité : Haute.
- Cause : chacune a un chemin d'accès qui ne passe pas par le contexte d'une requête authentifiée (§2). Correction : mécanisme prêt (formes `AGENCE` et `AGENCE_OU_AUTEUR`), garde de complétude du registre ; l'activation requiert de poser le contexte à chaque point d'entrée listé.
- Tests : `RegistreTests` (décision obligatoire), `FormeAgenceOuAuteurTests` (5 tests). Résultat : GREEN pour le mécanisme.
- Statut : **BLOCKED** (refonte du portail à jeton, des tâches, des écritures inter-agences) — une vulnérabilité seulement documentée n'est pas corrigée.

### RLS-07 — Droits du rôle d'exécution
- Tests : `test_runtime_role_cannot_disable_or_alter_the_protection` (7 instructions refusées : DISABLE/NO FORCE RLS, DROP/CREATE POLICY, remplacement de deux fonctions, `ALTER ROLE … BYPASSRLS`), `test_row_security_off_never_widens_access`. Résultat : GREEN sur le rôle du script jetable.
- Risque résiduel : le rôle réel de la recette/production n'a pas été inspecté.
- Statut : **FIXED AND VERIFIED** (instance jetable) ; **NOT VERIFIED** sur le serveur réel.

### RLS-08 — Discordance réglage / état des tables
- Correction : `manage.py rls` (activer refuse si le réglage est coupé), contrôle `E001`/`W001`. Tests : `CommandeEtControleTests`. Statut : **FIXED AND VERIFIED**.

## 8. Décisions humaines attendues

1. Créer le rôle de sauvegarde `BYPASSRLS` en lecture seule (RLS-05) et valider une restauration sous RLS.
2. Autoriser le branchement de `contexte_technique()` dans `executer_taches` et `distribuer_evenements`, et de `contexte_agence(...)` dans `personnel_pro` / rattachement (modifs hors de mon périmètre : application, tâches).
3. Choisir la conception du portail à jeton (fonction `SECURITY DEFINER` de recherche du jeton) avant de protéger les tables `md_locative_*`.
4. Date de la recette `DJANGO_RLS_ENABLED=true` puis `rls activer` ; tant qu'elle n'est pas validée, ne pas activer.
5. Statut des lignes `organisation_id IS NULL` (`05_DATABASE_ASSESSMENT.md`) : rendre la colonne NOT NULL simplifierait la politique.

## 9. Non prouvé

- Aucune exécution sur le serveur 148 ni sur une copie de ses données.
- Suite complète non lancée ; les tests voisins tournent avec RLS NON activé (valeur par défaut). Aucun test applicatif général n'a été rejoué avec RLS activé (les fabriques de test écrivent sans contexte, FORCE les bloquerait).
- Concurrence sous RLS, performances (les politiques utilisent `(SELECT fonction())` pour être évaluées une fois par requête, non mesuré ; les index `(organisation_id, …)` manquants, `05_DATABASE_ASSESSMENT.md`).
- Canaux auxiliaires : une violation d'unicité ou de clé étrangère peut révéler l'existence d'une ligne d'une autre agence (les vérifications d'intégrité ignorent RLS) ; suppression en cascade ORM d'une agence depuis une autre agence échouerait (échec sûr).
- Le rôle d'exécution et le propriétaire de la recette ne sont pas inspectés.
