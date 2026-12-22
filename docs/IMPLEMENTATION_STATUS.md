> **Historique (bandeau ajouté le 22/12/2026).** Document historique, ne pas utiliser pour l'état du code. Mesures au 22/12/2026 (commit `0b4d8d9`) : la ligne « Mission 1 » cite « 78 tests » contre 234 fichiers `test_*.py` et 3 715 méthodes `def test…` ; le tableau d'ensemble date du 26/11/2026 et les sections détaillées ne sont pas réalignées, les autres lignes sont **non vérifiées**. Le suivi courant est `docs/transformation/MASTER_PROGRESS.md` et `docs/livraison/AVANCEMENT.md`. Référence à jour : `docs/conception_v2/` (dossier de conception v2, décrit `4de350a`, écarts mesurés dans `docs/conception_v2/ECARTS_DEPUIS_LE_DOSSIER.md`) et `docs/transformation/01_ARCHITECTURE_AS_IS.md`.

# IMPLEMENTATION_STATUS — état d'avancement de JIPY66390-ABAD

Dernière mise à jour du tableau d'ensemble : 26 novembre 2026 (les sections détaillées sont datées). Ce fichier reflète la **réalité du code** ; il est mis à jour à chaque incrément.
Statuts : NOT_STARTED · IN_PROGRESS · IMPLEMENTED · TESTED · VERIFIED · BLOCKED · DEFERRED_PENDING_DECISION. « DONE » exige une preuve ; « VERIFIED » exige un contrôle indépendant.

## 1. Mission en cours

| Mission | Contenu | Statut | Preuve |
|---|---|---|---|
| **Mission 1 — audit intégral** | audits fonctionnel, architecture, sécurité, base de données, UX, qualité, registre des risques ; **aucun code modifié** | **IMPLEMENTED** (documents ; en attente de relecture et d'approbation) | `docs/audit/01` à `07` ; exécutions : `check`, `makemigrations --check`, `check --deploy`, 78 tests, `pip-audit`, test du champ SIRET ; analyse syntaxique du code |
| **Mission 2 — architecture cible** | technologies évaluées, modules, modèle de domaine, sécurité, API, événements, AI Gateway, migration, 15 ADR ; **aucun code modifié** | **IMPLEMENTED** (documents ; PROPOSÉ, rien n'est décidé) | `docs/architecture/01` à `07`, `docs/architecture/adr/` |
| Synthèses de la première passe | plan directeur, feuille de route, dette, décisions | **IMPLEMENTED** | `docs/*.md` |
| Missions 3 à 9 | voir `DECISION_LOG.md` §1bis | NOT_STARTED, DEFERRED_PENDING_DECISION ou BLOCKED | — |

## 2. Fondations (phases 1 à 4 de `ROADMAP.md`)

| Incrément | Statut | Bloqué par |
|---|---|---|
| R1.0 tests génériques d'isolation et de GET non destructif | NOT_STARTED | — |
| R1.1 filtre de compte dans l'extranet (S1 / SEC-01) | **TESTED** : 4 tests (`tests/test_extranet_isolation.py`), rouges avant le correctif (la requête d'un autre compte modifiait l'inscription et envoyait un e-mail : **observé à l'exécution**), verts après ; suite complète 82 tests OK. Reste : `inscription` cassée en elle-même (décision D5) | — |
| R1.2 clés étrangères des formulaires restreintes (S2 / SEC-02) | **TESTED pour tout ce qui porte un compte** : md_cptable, md_finance, md_travaux (propriétaire) — `tests/test_forged_references.py`, rouges avant / verts après ; suite 97 OK. **Non couvert, par construction : `location`, `bien`, `type_travaux`, `type_bail` n'ont aucun champ propriétaire en base (tables globales partagées entre comptes) ; les restreindre exige une migration, donc la décision D3.** | R1.0 |
| R1.0 (partie « aucun GET ne supprime ») + R1.3 suppressions en confirmation puis POST (S3 / SEC-03) | **TESTED** : 5 tests (`tests/test_destructive_get.py`) dont un **garde structurel** qui échoue si une vue supprime sur GET ; rouges avant, verts après ; suite complète 87 tests OK. 11 vues converties (10 routées, 1 non routée) par un mixin commun | — |
| R1.4 `\|safe`, HTTPS, journalisation (S6, S7) | **TESTED** : messages échappés (`test_message_escaping`, XSS reproduit puis corrigé) ; `SECURE_PROXY_SSL_HEADER` seulement si `DJANGO_BEHIND_TLS_PROXY=true` ; `LOGGING` console (`test_production_settings`, 5 tests dans un interpréteur isolé). Suite : 103 OK. **Non fait : les `help_text\|safe` des formulaires (textes écrits dans le code, risque faible) ; HSTS reste à 0 par défaut, à fixer au déploiement ; aucune vérification sur un vrai proxy.** | — |
| R1.5 limitation des tentatives de connexion (S9) | **TESTED** : 5 échecs par (IP, identifiant) puis 429 pendant 15 min, remise à zéro au succès, identifiant inconnu limité comme un existant (`tests/test_login_throttle.py`, 5 tests, 2 rouges avant). **Panne du cache : échec ouvert (connexion autorisée, erreur journalisée), testé.** **Limites : compteur dans le cache local = par processus (cache partagé requis avec plusieurs workers) ; derrière un proxy REMOTE_ADDR est celle du proxy ; pas de limite sur l'inscription ni la réinitialisation de mot de passe.** | — |
| R1.6 qualité (print, KeyError, `__str__`, README) | **TESTED** : `clean_date_fin` ne plante plus si la date de début manque et n'imprime plus ; `__str__` corrigés sur `FICHE_PHOTO` et `FICHE_INFOS_CONTACT_EXTRANET` ; test générique « aucun `__str__` ne lève » (`tests/test_quality_basics.py`) ; README aligné sur REQ-DEC-09. Suite : 115 OK. **La faute de champ `desigantion` est conservée (la renommer exige une migration).** | — |
| R1.7 extranet : corriger ou désactiver (S5) | **TESTED — option « désactiver » (D5, option recommandée, confirmée par l'utilisateur le 2026-11-24)** : POST d'inscription → 410, rien modifié, aucun e-mail ; bouton remplacé par un texte ; liste et désinscription conservées (`tests/test_extranet_signup_disabled.py`). Suite : 117 OK | D5 |
| R1.8 unicités par compte (S4) | **PARTIEL — TESTED pour les modèles qui portent `user`** : classe, type, journal (cptable), prêt (finance), dossier travaux, extranet ; `unique=True` global → `UniqueConstraint(user, champ)`, 4 migrations (assouplissement : toute donnée valide reste valide), formulaires qui refusent le doublon du même compte avec un message (`tests/test_per_account_uniqueness.py`, 5 tests, rouges avant). Migration jouée sur une base peuplée, aller-retour-aller OK (copie jetable ; **aucune donnée réelle testée, D3 reste ouverte**). Suite : 122 OK. **Non fait, exige un modèle de données (D3) : `FICHE_COMPTE_COMPTABLE` (code, désignation) et `FICHE_ECHEANCE` (numéro), qui n'ont pas de `user` direct ; `FICHE_TYPE_TRAVAUX`, `FICHE_PHOTO`, `FICHE_ORDRE_SERVICE`, `COMMONFIELD_*`, `FICHE_DOCUMENT.name` ; retour arrière de la migration impossible si des doublons inter-comptes existent entre-temps.** | D3 |
| Phase 2 organisation et rôles | **TESTED** (D2 validée le 2026-11-24) : voir la section « Phase 2 » plus bas | — |
| Phase 3 piste d'audit | **TESTED** (ADR-0006, ajout seul) : voir la section « Phase 3 » plus bas | — |
| Phase 4 PostgreSQL, conteneur, sauvegarde, CI | R4.1 à R4.4 **TESTED** (suite complète sur PostgreSQL 16, restauration réelle prouvée, CI à six étapes) : voir « Bilan de la Phase 4 » | **fournisseur Scalingo choisi le 2026-11-26** (`DECISION_LOG.md`) ; restent ouverts la région, le plan, le stockage objet, l'e-mail transactionnel, D11 et D12 ; **rien n'est déployé** |

## 3. Phases conditionnelles

| Phase | Statut | Bloqué par |
|---|---|---|
| 5 MOD-00 minimal | **TESTED pour tout le code (P5.1 à P5.5)** depuis le GO du 2026-11-26 ; la matrice contient 17 **brouillons non activés** | **validation de la matrice par un juriste** avant la mise en production (REQ-DEC-05 et 20) ; un pilote ; les entretiens |
| 6 gestion locative | **TESTED** (P6.1 à P6.5, GO du responsable du 2026-11-24), **sans entretiens** ; REQ-DEC-02 **non levée** | hypothèses à valider : `docs/entretiens/TRAME_ENTRETIEN_PHASE6.md` |
| modules restants (syndic, transaction, état des lieux…) | BLOCKED | entretiens ; aucun GO |
| 7 automatisation, IA | **EN COURS depuis le GO du responsable du 2026-11-26** : P7.1 (relances proposées en brouillon, validation humaine obligatoire) et P7.2 (alerte d'accueil) **TESTED** ; **aucune IA**, aucun planificateur | cadre écrit pour toute IA (fournisseur, lieu de traitement, accord sur les données) ; un pilote en production ; MOD-00 en production |

## 4. Ce qui existe déjà et est validé (point de départ)

| Élément | Statut | Preuve |
|---|---|---|
| GED privée (stockage, téléchargement, validation, unicité par compte) | **TESTED** | `tests/test_ged.py` (23) |
| Registre des mandats | **TESTED** | `tests/test_mandats.py` (25) |
| Accueil : échéances réelles, rien d'inventé | **TESTED** | `tests/test_home.py` (14) |
| Isolation en lecture des listes | **TESTED** | `tests/test_data_isolation.py` (7 tests, 10 listes) |
| CSRF : aucune vue exemptée | **TESTED** | `tests/test_csrf.py` (3) |
| Charte et contrastes AA | **TESTED** | `tests/test_design_tokens.py` (5) |
| Pages principales servies | **TESTED** | `tests/test_pages_smoke.py` (1) |
| `md_cptable`, `md_finance`, `md_travaux`, `md_extranet`, `accounts` (écrans) | **IMPLEMENTED** (non validés) | aucun test dédié |
| `md_locative`, `md_etat_lieu`, `md_syndic`, `md_transaction` | modèles seuls ou vides | pas d'écran |

## 5. Réserves en vigueur

Secrets de l'historique : **non révoqués** (REQ-DEC-18). Droits sur le code : **non établis** (STRAT-DEC-07). Aucune poussée, aucun partage, aucune démonstration. Aucune porte (G1 à G10) n'est déclarée franchie par ce document.

## Phase 2 — Agence, équipe, rôles (D2 validée le 2026-11-24)

| Incrément | Statut | Preuve |
|---|---|---|
| R2.1 application `core` : `Organisation`, `Membre`, `Role`, reprise des comptes | **TESTED** | `tests/test_core_organisations.py` (10 tests : rôles, organisation automatique à la création d'un compte, une agence par utilisateur, reprise rejouable, **fonction de migration exécutée sur modèles historiques**) ; migration jouée sur base peuplée jetable : reprise, retour arrière (comptes conservés), rejeu. Suite : 132 OK. **Le périmètre n'est appliqué à aucun module : c'est R2.2** |
| R2.2 appliquer le périmètre aux modules | **TESTED pour tous les modules qui ont des vues** : `md_reg`, `md_GED`, `md_cptable`, `md_finance`, `md_travaux`, `md_extranet` et le tableau de bord ; `core/scope.py` ; un collègue gère les fiches de l'agence, une autre agence obtient 404 ; l'auteur n'est fixé qu'à la création. `tests/test_scope_organisation*.py` (22 tests, rouges avant ; mutation vérifiée sur l'auteur). Suite : 153 OK ; recherche : plus aucun filtre par compte dans le code applicatif. **Les modules `md_locative`, `md_etat_lieu`, `md_syndic`, `md_transaction` n'ont pas de vues (3 à 6 lignes). Limites : l'unicité en base reste par compte (contrainte `(user, champ)`), étendue à l'agence seulement dans les formulaires ; le chemin de stockage des documents utilise l'identifiant de l'auteur ; l'administration Django (`/admin/`) n'est pas scopée ; aucun écran pour rattacher un membre à une agence ; l'unicité de l'e-mail de propriétaire est par compte en base.** | — |
| R2.3 rôles appliqués dans les vues | **TESTED** : `core/middleware.py` (contrôle central avant la vue) : lecture seule et utilisateur sans agence → 403 sur toute écriture (POST, PUT, PATCH, DELETE) des modules `md_*` et `annonces` ; collaborateur et gérant écrivent ; connexion, déconnexion et « mon compte » restent accessibles ; effet immédiat d'un changement de rôle ; garde structurel : une route d'un module non classé fait échouer le test (`tests/test_roles.py`, 9 tests, 8 rouges avant). Suite : 162 OK. **Limites : collaborateur et gérant sont aujourd'hui équivalents (aucune action réservée au gérant n'existe : voir D9) ; les boutons d'écriture restent affichés aux lecteurs (ils obtiennent un 403 texte, pas une page soignée) ; `/admin/` n'est pas soumis aux rôles ni au périmètre ; aucun écran de gestion des membres.** | — |

R1.8 : avec D3 = non, les unicités restantes (`FICHE_COMPTE_COMPTABLE`, `FICHE_ECHEANCE`, tables partagées, GED) seront traitées avec l'application du périmètre par organisation (R2.2), pour éviter de migrer deux fois (utilisateur puis organisation).

### R2.3 affinée par D9 (2026-11-24)
Suppression réservée au gérant, toutes méthodes (page de confirmation comprise), par le nom de route (« supprim »). Garde structurel : une route qui supprime sans ce nom fait échouer le test. `tests/test_roles.py` : 13 tests. Suite : 166 OK. **Reste : écran de gestion des membres et invitation (D10), après R3.1.**

## Phase 3 — Piste d'audit (ADR-0006)

| Incrément | Statut | Preuve |
|---|---|---|
| R3.1 `AuditEvent` en ajout seul, service unique, actions sensibles journalisées | **TESTED** | `audit/` (modèle, `record()`, contexte de requête, signaux, administration en lecture seule). `tests/test_audit.py` (26 tests). **Ajout seul** : l'ORM refuse (`PermissionError`) la modification et la suppression, y compris par `QuerySet` ; sur SQLite des **déclencheurs de base** refusent aussi les requêtes directes (vérifié sur une base réelle : installation, effet, retour arrière, rejeu). **Événements** : connexion réussie et échouée (ni identifiant saisi ni mot de passe conservés), connexion bloquée, déconnexion, suppression réelle d'un objet métier (journalisée à l'effacement, pas déduite d'une redirection : un classeur refusé puis redirigé n'est pas compté), refus de rôle (lecture seule, suppression réservée au gérant), téléchargement de document. Une clé de détails évoquant un secret (mot de passe, jeton, clé, secret) est refusée. Une panne d'écriture est journalisée sans interrompre l'utilisateur. Suite : 190 OK |

**Limites et décisions ouvertes :**
- Pas de chaînage de hachage (« à décider », ADR-0006) ; la durée de conservation n'est pas fixée (métier et juridique).
- **Déclencheurs seulement sur SQLite.** Sur un autre moteur, l'ajout seul ne repose que sur l'application ; à écrire et tester avec PostgreSQL (Phase 4, D4). `manage.py flush` et les tests de type `TransactionTestCase` échouent tant que les déclencheurs sont installés.
- Échec d'écriture : ouvert (journalisé dans le logger `audit`), jamais bloquant ; à resserrer pour les objets à valeur légale.
- Non journalisés : créations et modifications, lectures hors téléchargement, refus par appartenance (réponse 404 uniforme, indiscernable d'un identifiant inexistant), invitations et changements de rôle (écran des membres, D10, pas encore construit), `/admin/`.
- L'adresse est `REMOTE_ADDR` : derrière un proxy, celle du proxy.
- Aucun écran de consultation pour le gérant ; l'administration Django (lecture seule) n'est pour l'instant utilisable que par un super-utilisateur.
- La déconnexion reste une requête GET (défaut préexistant : un lien tiers peut déconnecter un utilisateur).

## Phase 2 (suite) — Invitation par e-mail (D10)

| Incrément | Statut | Preuve |
|---|---|---|
| R2.4 invitation d'un membre par e-mail avec jeton à usage unique | **TESTED** | `core/invitations.py`, `core/views.py`, `core/forms.py`, `core/permissions.py`, modèle `Invitation`. `tests/test_invitations.py` (28 tests). Le **gérant seul** invite (rôle collaborateur ou lecture seule ; jamais gérant). Jeton aléatoire de 256 bits, **stocké uniquement haché** ; usage unique (consommation atomique) ; valable 7 jours ; la personne choisit son mot de passe (validé par les règles de Django) : **aucun mot de passe par e-mail**. Une adresse qui a déjà un compte est refusée (un compte = une agence). Nouvelle invitation = ancienne invalidée ; révocation par le gérant de l'agence seulement (404 ailleurs). Lien invalide, expiré, révoqué ou utilisé : même réponse 404. L'agence vide créée avec tout compte est supprimée à l'acceptation. Audit : invitation envoyée, révoquée, acceptée (ni adresse ni jeton enregistrés). Un échec d'envoi annule l'invitation. Suite : 218 OK |

**Limites :**
- **Aucun envoi réel vérifié** : les tests utilisent la boîte aux lettres en mémoire. La configuration SMTP actuelle (Gmail, identifiants par l'environnement) n'a pas été essayée ; la délivrabilité (SPF/DKIM) est à vérifier au déploiement.
- Le lien utilise le schéma et l'hôte de la requête ; derrière un proxy TLS, déclarer `DJANGO_BEHIND_TLS_PROXY=true` pour obtenir des liens `https`.
- Pas de limitation du nombre d'invitations par gérant ni des essais de jetons (le jeton de 256 bits rend la devinette sans objet).
- **Reste de la gestion des membres (D9) non construit** : changer le rôle d'un membre, retirer un membre, promouvoir un gérant, quitter l'agence. Les événements d'audit correspondants (changement de rôle, révocation d'accès) restent donc à écrire avec ces écrans.
- Le nom d'utilisateur du compte créé est l'adresse e-mail (convention de l'application).
- `makemigrations --check` signale encore la migration `auth` 0013 « fantôme » (SEC-12), antérieure à ces changements.

## Phase 4 — Hébergement, sauvegarde, intégration continue (D4 : agnostique)

| Incrément | Statut | Preuve |
|---|---|---|
| R4.1 intégration continue minimale | **TESTED en local ; workflow GitHub NON exécuté** | `scripts/ci.sh` (5 étapes : `check`, aucune modification de modèle sans migration pour nos applications, migrations depuis une base vide, `check --deploy` **sans aucun avertissement** en configuration de production, tests) exécuté de bout en bout dans une copie jetable : toutes les étapes réussies, 227 tests OK. `tests/test_ci_contract.py` (9 tests) et `tests/test_production_settings.py` (7 tests) : `check --deploy` propre devient un test ; le chemin SQLite est pilotable (`DJANGO_SQLITE_PATH`) ; HSTS sous-domaines et préchargement sont des **choix irréversibles, faux par défaut** (`DJANGO_HSTS_INCLUDE_SUBDOMAINS`, `DJANGO_HSTS_PRELOAD`), activés seulement dans la vérification de CI. |

**Limites R4.1 :**
- `.github/workflows/ci.yml` (lecture seule du dépôt, aucun secret) n'a **jamais tourné** : le dépôt n'est pas poussé. Les actions `actions/checkout@v4` et `actions/setup-python@v5` sont référencées par version majeure, non vérifiées ici ; épingler par empreinte avant un usage sensible.
- La tâche `pip-audit` (SEC-17) n'a pas été exécutée ici.
- `makemigrations --check` ne porte que sur **nos** applications : la migration `auth` 0013 « fantôme » (SEC-12, e-mail unique obtenu en modifiant le champ à l'import) la ferait échouer si elle était incluse ; la corriger relève de D6 (modèle utilisateur).
- La CI n'exécute que SQLite : le comportement sur PostgreSQL sera vérifié avec R4.3.

| R4.3 PostgreSQL (UE) et transfert depuis SQLite ; base et e-mail par l'environnement | **TESTED sur un PostgreSQL 16 local jetable ; aucun hébergeur** | `DJANGO_DATABASE_URL` (analyse testée : `tests/test_database_settings.py`, 10 tests ; TLS exigé pour une base distante en production ; aucun message d'erreur ne reproduit le mot de passe). Dépendances ajoutées : `psycopg[binary]`, `gunicorn`. **Suite complète sur PostgreSQL : 239 OK** (et SQLite). A révélé que la piste d'audit n'était **pas** protégée sur PostgreSQL : migration `audit/0004` (déclencheurs UPDATE, DELETE, TRUNCATE) vérifiée (installation, retour arrière, rejeu). Modèle de rôles (`scripts/postgresql_roles.sql`) : le rôle d'exécution n'a que SELECT et INSERT sur l'audit, vérifié avec l'application réelle. Transfert SQLite → PostgreSQL d'un jeu d'exemple : effectifs, liens et séquences corrects. Procédure, vérifications et **non vérifié** : `docs/ops/POSTGRESQL.md`. Job PostgreSQL ajouté au workflow (jamais exécuté). La configuration de l'e-mail par l'environnement existe déjà (`EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DJANGO_DEFAULT_FROM_EMAIL`) ; l'hôte et le port SMTP restent écrits dans le code (Gmail). |

| R4.2 conteneur d'exécution | **TESTED (image construite et exécutée contre PostgreSQL en conteneur) ; aucun hébergeur** | `Dockerfile`, `.dockerignore`, `scripts/healthcheck.py`, `core/health.py` (`/healthz/`), WhiteNoise (statiques), dossiers de données par l'environnement (`DJANGO_MEDIA_ROOT`, `DJANGO_STATIC_ROOT`). 17 tests Python (`tests/test_health.py`, `tests/test_container_files.py`, rouges avant) + contrôle réel de l'image (hors dépôt) : construction, aucun secret dans l'image, uid 10001, TLS exigé par défaut pour une base distante, `migrate` depuis une base vide, HEALTHCHECK `healthy`, 301 vers HTTPS, page de connexion et statique servis derrière un proxy déclaré, base arrêtée → 503 sans détail, aucun résidu Docker. Suite : 256 OK ; `scripts/ci.sh` complet OK. Détails et **non vérifié** : `docs/ops/CONTENEUR.md`. |

| R4.4 sauvegarde et **restauration testée** | **TESTED sur un PostgreSQL 16 local jetable ; aucun hébergeur** | `scripts/backup.sh`, `restore.sh`, `restore_drill.py/.sh`, `checksums.py`, `with_pg_env.py` (le mot de passe passe par l'environnement, jamais par un argument) ; analyse de l'URL de base factorisée dans `src/dburl.py` (partagée avec les réglages). `tests/test_backup_restore.py` (14 tests, rouges avant). **Exercice réel** : sauvegarde puis restauration dans une base neuve, 73 tables et 386 lignes identiques, déclencheurs d'audit restaurés et efficaces, migrations à jour, fichiers identiques, écriture possible ensuite, sauvegarde altérée et base non vide refusées. **Sabotage volontaire détecté** (données d'audit omises : `3 → 0`). Suite : 270 OK sur PostgreSQL et SQLite. Détails et **non vérifié** : `docs/ops/SAUVEGARDE.md`. |

**Limites R4.4 (décisions à prendre) :** objectifs de reprise RPO/RTO, fréquence et conservation (D11) ; chiffrement et copie hors site, non faits (D12) ; cohérence entre conservation des sauvegardes et droit à l'effacement (juridique) ; aucune planification installée ; PITR et services gérés non évalués.

## Relecture du code de la Phase 4 (secrets, entrées-sorties, nommage)

- **Secrets** : aucun littéral dans les scripts ni le code (clés, mots de passe et noms de bases de contrôle tirés au hasard) ; le mot de passe de la base ne passe jamais par un argument de commande ni par un message d'erreur.
- **Nommage** : sans remarque.
- **Gestion d'erreurs : 4 défauts trouvés et corrigés (tests rouges d'abord, `tests/test_backup_restore.py` et `tests/test_ci_contract.py`)** : fichier illisible ou nom à séparateur dans `SHA256SUMS` (trace Python au lieu d'un refus clair) ; refus de permission à l'exécution dans `with_pg_env.py` ; `pg_dump` absent ou fichier restauré manquant dans l'exercice ; **`scripts/ci.sh` migrait la base désignée par `DJANGO_DATABASE_URL` si elle était définie dans l'environnement du développeur** (l'étape « base vide » n'était vide que sous SQLite) : la variable est désormais ignorée sauf `CI_ALLOW_DATABASE_URL=true`, que seul le job PostgreSQL (base jetable) positionne. Exercice de restauration rejoué après correction : 12 vérifications OK ; suite : 277 OK sur PostgreSQL.
- `pip-audit` exécuté : aucune vulnérabilité connue.

**Passe outillée avec `ruff` (nommage `N`, sécurité de type bandit `S`, exceptions larges `BLE` et `E722`, logique `B`, `F`)**, sur tout le code ajouté par la branche. Commande : `uvx ruff check --select N,S,BLE,E722,B,F --no-cache <fichiers Python nouveaux>` (et `--select S105,S106,S107,BLE,E722,F` sur les tests nouveaux).
- Résultat final : **aucun constat** sur les 29 fichiers Python nouveaux (hors migrations et tests) ni sur les tests nouveaux. Aucun mot de passe codé en dur n'a jamais été signalé dans le code ; la sentinelle de fuite de secret des tests est désormais aléatoire.
- 13 constats au premier passage, traités : exceptions renommées `InvitationInvalideError` et `AdresseDejaUtiliseeError` (convention, avec test) ; variable `User` renommée `user_model` ; **`PORT` du contrôle de santé non validé** (une valeur comme `8000/../x` envoyait une requête : défaut réel, test rouge d'abord, corrigé) ; noms de tables interpolés dans une requête SQL de l'exercice de restauration (désormais échappés par `quote_identifier`, avec test) ; appels de processus et ouverture d'URL justifiés ligne par ligne (`noqa` avec raison : arguments internes, sans shell, schéma `http` et hôte écrits en dur).
- **Constats hérités, volontairement non touchés** (*mention périmée : soldés le 2026-11-24, voir « Nettoyage du lint » ci-dessous*) : 88 dans les fichiers que j'ai modifiés, dont 2 sur des lignes que j'ai retouchées mais dont le nom existait déjà (`typCpt_id`, paramètre d'URL existant ; `typCptables`). Les renommer changerait des URL ou des gabarits existants : hors périmètre.
- Exercice de restauration et suite complète rejoués sur PostgreSQL après ces changements : 12 vérifications OK, 287 tests OK.
- **Passe `ruff` branchée dans la CI** (`scripts/ci.sh`, étape 1/6, échec rapide ; `ruff==0.17.6` épinglé dans `requirements-dev.txt`, absent des dépendances d'exécution et donc de l'image). Périmètre : le code écrit pendant la remise à niveau (`core`, `audit`, `scripts`, `src/dburl.py`, trois fichiers de `accounts/utility`) avec les règles `N,S,BLE,E722,B,F`, et tout `tests/` avec `S105,S106,S107,BLE,E722,F`. **Prouvé par sabotage** : un mot de passe en dur (S105) et une exception nue (E722) font échouer le script dès l'étape 1 (code 1) ; sur le code sain, les six étapes passent (290 tests). Les 8 imports inutiles d'anciens tests ont été retirés pour que `tests/` entier soit vérifiable.
- **Périmètre volontairement limité** : les 88 constats hérités des fichiers modifiés ne sont pas dans cette porte (voir ci-dessus). Étendre la porte au reste du dépôt = nettoyer ces constats d'abord, ce qui touche des noms d'URL et de gabarits : à planifier comme un chantier à part.

## Bilan de la Phase 4

R4.1 à R4.4 sont **TESTED en local** ; **aucun hébergeur n'est choisi** (D4 : agnostique). Rien de ce qui touche GitHub (workflow, `pip-audit`, job PostgreSQL) n'a été exécuté, le dépôt n'étant pas poussé.

## Première exécution du workflow GitHub (2026-11-24)

La branche `security/phase1-isolation` a été poussée (35 commits, `8e87435`). **L'exécution déclenchée par la poussée a échoué au démarrage** : `startup_failure`, 0 job lancé, aucune ligne de journal. Constats :
- `.github/workflows/ci.yml` est **valide** : `actionlint 1.7.12` ne signale rien, alors qu'il détecte bien une erreur volontaire dans un fichier témoin ; le YAML se charge et contient les 3 jobs attendus.
- Les Actions sont activées pour le dépôt (`enabled=true`, `allowed_actions=all`).
- **Cause : au niveau du compte ou du dépôt, pas du fichier.** Un workflow **trivial** (`echo ok`, poussé sur une branche jetable puis supprimée) échoue de la même façon (`startup_failure`) : aucun workflow ne démarre sur ce dépôt. Ce n'est donc pas une erreur de syntaxe ni de contenu de `ci.yml`. **Cause exacte non lue** : l'API accessible avec le jeton actuel ne l'affiche pas. À lire dans l'interface GitHub (onglet Actions de la branche) ; pistes les plus courantes : limite de minutes ou facturation du compte pour un dépôt privé, politique du compte sur les Actions. Aucune correction du dépôt n'est à attendre tant que ce point n'est pas réglé côté compte.
- **Conséquence : la CI GitHub n'a donc toujours jamais exécuté `scripts/ci.sh`**, le job PostgreSQL ni `pip-audit`. Les 290 tests restent vérifiés localement uniquement.

## Phase 2 (suite) — Gestion des membres (D9, reste)

| Incrément | Statut | Preuve |
|---|---|---|
| R2.5 le gérant gère les membres : rôle, promotion, retrait d'accès | **TESTED** (SQLite et PostgreSQL 16 jetable) | `core/members.py`, vues `equipe_changer_role`, `equipe_desactiver_membre`, `equipe_reactiver_membre`, page d'équipe. `tests/test_members.py` (30 tests). Retirer l'accès = **désactiver le compte** (réversible) : ni le compte, ni l'appartenance, ni les fiches ne sont supprimés ; les fiches du membre restent visibles de l'agence. Une agence garde toujours au moins un gérant actif (un gérant désactivé ne compte pas) ; on ne peut pas désactiver son propre accès ; promotion en gérant par changement de rôle. Audit : rôle modifié (ancien et nouveau rôle), accès désactivé, accès réactivé, sans adresse e-mail. |
| Correctif d'authentification découvert en chemin | **TESTED** | `EmailAuthBackend` **ne vérifiait pas `is_active`** : un compte désactivé pouvait se connecter par e-mail et sa session restait valide. Il refuse maintenant les comptes inactifs (connexion et session en cours), les identifiants vides ou `None`, et les adresses en double (`MultipleObjectsReturned`, SEC-12) au lieu d'une erreur 500. |

**Vérifié avant de conclure (et non après) :** script CI complet (étape `ruff` comprise, `accounts/authentication.py` ajouté à son périmètre) : 6 étapes OK, 319 tests ; suite complète sur PostgreSQL : 320 OK (les verrous de lignes `select_for_update` n'ont d'effet que là) ; **trois sabotages détectés** : backend sans test d'activité, règle du dernier gérant supprimée, auto-désactivation permise. Le troisième n'était **pas** détecté au premier essai (mon test était protégé par la règle du dernier gérant) : un test isolé a été ajouté.

**Limites :** pas de page de confirmation avant la désactivation (action réversible) ; la concurrence réelle (deux retraits simultanés du dernier gérant) n'est pas testée, seulement l'effet de verrouillage de la transaction ; un membre désactivé reste dans la liste de l'agence ; la réinitialisation de mot de passe d'un compte désactivé n'a pas été examinée ; l'e-mail d'un membre n'est pas modifiable par le gérant.

## R1.8 (fin) — Unicités des comptes comptables et des échéances

| Incrément | Statut | Preuve |
|---|---|---|
| Échéance : numéro **unique par prêt** (et non plus dans toute l'application) | **TESTED** (SQLite et PostgreSQL 16 jetable) | `UniqueConstraint(pret_immo, numero_echeance)` ; le numéro 1 peut exister dans chaque prêt ; un doublon dans le même prêt est refusé **avec un message** par les formulaires de création et de modification (le prêt n'est pas un champ du formulaire : Django ignorerait la contrainte et provoquerait une erreur 500). Le message ne révèle plus la donnée d'un autre client (SEC-05). |
| Compte comptable : code et désignation **uniques par agence** | **TESTED** (SQLite et PostgreSQL 16 jetable) | Nouvelle colonne `user` recopiée de la classe à chaque enregistrement (ne peut pas être forcée) ; `UniqueConstraint(user, code)` et `(user, désignation)` ; contrôle étendu à toute l'organisation dans le formulaire. **Migration en trois temps** (`0003` colonne nullable, `0004` remplissage depuis la classe, `0005` non nul + contraintes) : sur PostgreSQL, mélanger données et schéma dans une transaction échoue. |
| `tests/test_unique_accounts_installments.py` | 14 tests, 8 rouges avant | Migration validée sur **bases peuplées avant migration** (SQLite et PostgreSQL) : 3 comptes de 2 agences reçoivent le bon propriétaire, retour arrière et rejeu OK. Suite : 335 OK sur SQLite et sur PostgreSQL. |

**Défauts antérieurs révélés par ces tests, corrigés :** (1) après une modification **réussie** d'une échéance, la vue redirigeait avec un seul argument alors que la route en exige deux : la donnée était enregistrée puis l'utilisateur recevait une erreur 500 ; (2) un formulaire de création d'échéance refusé était réaffiché sans le prêt dans le contexte : erreur 500 sur toute saisie invalide.

**Vérifié avant de conclure :** script CI complet (6 étapes, 335 tests) ; mes lignes ajoutées passent `ruff` (N,S,BLE,E722,B,F), aucun motif de secret, aucune entrée-sortie ; **quatre sabotages détectés** (propriétaire non recopié, contrôle d'agence retiré, contrôle par prêt retiré, redirection annulée). Un cinquième essai n'avait pas été appliqué (motif présent deux fois) : refait en ciblant le seul formulaire de compte.

**Limites :** la contrainte reste par compte en base (étendue à l'agence par le formulaire seulement) ; un compte dont la classe change de propriétaire change de propriétaire (le propriétaire suit la classe) ; les unicités restantes de R1.8 (`FICHE_TYPE_TRAVAUX`, `FICHE_PHOTO`, `FICHE_ORDRE_SERVICE`, `COMMONFIELD_*`, `FICHE_DOCUMENT.name`) ne sont pas traitées ; la donnée étant antérieure à D3, la migration n'a été éprouvée que sur des jeux d'exemple.

## Preuve des gardes d'erreur des scripts (revue de l'ensemble de la branche)

Chaque garde d'exception des scripts (`with_pg_env.py`, `checksums.py`, `restore_drill.py`, `healthcheck.py`) a été **neutralisée une à une** dans une copie jetable, et le test correspondant doit échouer. Résultat final : **11 gardes sur 11 détectées** (commande introuvable 127, exécution impossible 126, URL invalide, accès au dossier, `SHA256SUMS` illisible, signature et vérification d'un fichier illisible, `pg_dump` introuvable, serveur injoignable, empreinte d'un fichier absent, contrôle de santé).

Ce passage a trouvé des trous que les revues précédentes avaient laissés :
- **4 gardes sans aucun test** (commande introuvable, accès au dossier, serveur injoignable, fichier restauré manquant) : tests ajoutés.
- **1 garde dont le test était trop faible** (URL invalide de `with_pg_env`) : il n'exigeait qu'un code non nul, ce qu'une trace Python aurait aussi satisfait. Il exige maintenant le code 2, l'absence de trace et un message explicite. Le sabotage ne l'avait pas détectée avant ce durcissement.

Au même moment : script CI complet OK (6 étapes, 339 tests), aucun fichier sensible ni motif de secret sur l'ensemble des différences avec `master`.

**Limite :** l'outil de sabotage vit dans le dossier temporaire de la session (chemins en dur) et n'est pas versionné. Les résultats sont ici ; un outil portable reste à écrire si l'on veut le rejouer à l'avenir.

## SEC-06 — Clé privée de paiement : cesser de l'exposer (D8 reste ouverte)

| Incrément | Statut | Preuve |
|---|---|---|
| La clé privée n'est plus affichée, renvoyée, indexée ni visible dans l'administration | **TESTED** (SQLite et PostgreSQL 16 jetable) | `tests/test_payment_key.py` (12 tests, 8 rouges avant). Liste : « Enregistrée » à la place de la valeur ; formulaires : champ de type mot de passe, **jamais renvoyé** dans la page, y compris après une saisie refusée ; à la modification, **vide = conserver** la clé enregistrée ; obligatoire à la création ; index de la colonne retiré (migration `0006`) ; administration : le champ est exclu. Autres agences : toujours 404. |

**Vérifié avant de conclure :** script CI complet (6 étapes, 351 tests) ; suite complète sur PostgreSQL (351) ; **quatre sabotages détectés** (liste qui réaffiche la clé, champ redevenu texte, « vide » qui écrase la clé, administration qui réaffiche le champ) ; migration éprouvée sur une base SQLite déjà peuplée (la clé enregistrée survit, l'index disparaît, retour arrière OK) ; `ruff` N,S,BLE,E722,B,F : 0 constat sur mes lignes ; 0 motif de secret.

**Ce que cet incrément NE résout PAS :**
- **La valeur reste stockée en clair en base** et dans toute sauvegarde déjà faite. Une clé réelle déjà saisie doit être considérée comme exposée : **la révoquer chez le prestataire** et en émettre une nouvelle.
- **Décision D8, toujours ouverte :** que contient réellement ce champ ? **Aucun code de l'application ne l'utilise** (aucun appel à un service de paiement). Recommandation : **retirer le champ** (une clé secrète que rien n'utilise n'est qu'un risque) ; si un usage réel apparaît, la **chiffrer** avec une clé tenue hors de la base, ce qui demande une dépendance de chiffrement et une décision sur la gestion de cette clé. Aucun des deux n'a été fait.
- La clé est encore transmise une fois en HTTP(S) lors de la saisie (inévitable) et visible de toute personne qui lit la base.

## SEC-13 — Pages d'erreur (2026-11-24)

| Incrément | Statut | Preuve |
|---|---|---|
| Pages 404, 403, 400 et 500 en français, sans détail technique | **TESTED** (SQLite) | `templates/404.html`, `403.html`, `400.html`, `500.html`, `base_erreur.html`, `core/http.py`. `tests/test_error_pages.py` (11 tests, 9 rouges avant). La 404 n'écho jamais l'adresse demandée ; la 403 n'affiche jamais le message interne de l'exception ; la 400 ne révèle ni l'hôte refusé ni `ALLOWED_HOSTS` ; la 500 cache la cause et ne contient **aucune balise de gabarit** (autonome : rendue sans session, parfois base en panne). Les refus de droits du projet (lecture seule, suppression réservée au gérant, équipe réservée au gérant, invitation) étaient du texte brut : ils utilisent maintenant la page 403 avec leur explication. |

**Vérifié avant de conclure :** script CI complet (6 étapes, 362 tests) ; **quatre sabotages détectés**, dont deux avaient d'abord été mal posés : le sabotage de la page 403 ne prouvait rien au premier essai (test sans message interne à fuiter, puis sabotage placé dans une branche jamais affichée). Test durci, sabotage replacé, détecté.

**Limites :** la page 500 n'a pas été éprouvée avec une vraie base en panne (seulement un incident simulé dans une vue) ; `403_csrf.html` (échec CSRF) existait déjà et n'a pas été harmonisée ; la 404 des utilisateurs déconnectés n'a pas de menu.

## Plateforme de démonstration (2026-11-24)

| Incrément | Statut | Preuve |
|---|---|---|
| Jeu de données de démo, tous types d'utilisateurs, tous les modules | **TESTED** (SQLite et PostgreSQL 16 jetable) | `python manage.py seed_demo [--with-admin]` (`core/demo/`, `core/management/commands/seed_demo.py`, guide `docs/DEMO.md`). Agence principale (gérant, collaborateur, lecteur) + agence témoin (isolation) + administrateur en option. Données fictives pour : propriétaires, mandats et projets, GED (classeurs et fichiers), comptabilité (classes, comptes, journaux, opérations, clé de paiement factice), prêts et échéances, travaux, espaces propriétaires. Dates relatives à aujourd'hui : les alertes de l'accueil s'affichent. `tests/test_demo_platform.py` (30 tests) et `tests/test_core_organisations.py` (+2). |
| **Jamais destructif** | **TESTED** | `get_or_create` sur des clés naturelles : relancer ne change rien (comptes, mots de passe, données éditées à la main, données sans rapport) ; aucun appel de suppression dans le code de démo (vérifié par un test). |
| Mode démo | **TESTED** | `DJANGO_DEMO_MODE` : bandeau « Plateforme de démonstration : toutes les données sont fictives » ; moteur d'e-mail choisi par `DJANGO_EMAIL_BACKEND`, console par défaut en démo (les liens d'invitation s'affichent dans le serveur) ; la commande **refuse de s'exécuter** hors démo ou développement. Option `sans_agence_automatique` du signal de création de compte (aucune agence vide à jeter). |
| Mots de passe | **TESTED** | Aucun dans le dépôt : générés au hasard (16 caractères) à la création, affichés **une fois** ; ou `DEMO_PASSWORD` commun (12 caractères minimum, validé, vide ou blanc = non défini, valeur jamais répétée dans les erreurs). Valeurs limites testées (11 refusé, 12 accepté, 16 chiffres refusés). |

**Vérifié avant de conclure :** script CI complet (6 étapes, 397 tests) ; suite complète sur PostgreSQL (397) ; la vraie commande exécutée deux fois sur SQLite et sur PostgreSQL (« (inchangé) » à la seconde) ; alertes de l'accueil lues sur une base de démo réelle (le guide a été corrigé d'après elles) ; **six sabotages détectés** (mode démo non vérifié, mise à jour de l'existant, mot de passe réinitialisé, option sans agence ignorée, longueur minimale non contrôlée, agence témoin aux mêmes noms). Une première série de sabotages était **invalide** : mon harnais ne découpait pas les modules de test, et l'état sain échouait lui aussi ; refaite avec un harnais correct, état sain vérifié avant et après.

**Limites :** pas d'écran de liste des prêts (un prêt s'ouvre par son adresse) ; lieux, biens, types de bail et de travaux communs à toutes les agences ; dates figées au premier jour de création ; pas de remise à zéro (volontaire) ; un échec en cours d'exécution annule la base (transaction) mais peut laisser des fichiers fictifs orphelins dans le stockage privé ; **ne pas ouvrir la démo à des personnes extérieures avant la rotation des secrets (SEC-04) et le choix d'un hébergeur (D4).**

**Correction après la revue de la démo :** le contrôle de nommage (`ruff N`) a relevé deux constats `N806` dans un de mes tests antérieurs (`tests/test_core_organisations.py`, variables `HistoricalUser` et `Historical`), pas dans le code de démo : renommés. Les 11 sous-processus lancés par les tests (`S603`, `S607`) sont maintenant **justifiés ligne par ligne** et la porte de la CI applique ces deux règles aux tests : prouvé par sabotage (un sous-processus non justifié dans un test fait échouer `scripts/ci.sh` à l'étape 1). Script CI complet : 6 étapes, 397 tests.

## Écrans des prêts (2026-11-24)

| Incrément | Statut | Preuve |
|---|---|---|
| Liste des prêts de l'agence (`/md_finance/prets/`) : code, désignation, propriétaire, montant, échéances réglées / total, retards, prochaine échéance | **TESTED** | `tests/test_loans_screen.py` (20 tests), une seule série de requêtes quel que soit le nombre de prêts (test N+1) |
| Échéancier d'un prêt (`/md_finance/prets/<n>/echeances/`) : ordre, statut réglée / en retard / à venir | **TESTED** | statut vérifié échéance par échéance ; prêt d'une autre agence = 404 |
| Navigation, accueil et retours de suppression / création rebranchés sur la liste | **TESTED** | menu et alertes de l'accueil, redirections testées |
| Démo : les testeurs atteignent les prêts sans connaître d'adresse | **TESTED** | parcours réel sur PostgreSQL : 2 prêts (« 5 / 12 1 en retard », « 0 / 6 »), 12 échéances (5 réglées, 1 en retard, 6 à venir), agence témoin : rien, accès direct 404 |

**Vérifié avant de conclure :** script CI complet (6 étapes, 418 tests) ; suite complète sur PostgreSQL (418) ; six sabotages détectés (périmètre de la liste, N+1, règle de retard, périmètre de l'échéancier, redirection, échappement), état sain avant et après ; l'un d'eux (règle de retard inversée) n'était d'abord pas détecté par le test de l'échéancier seul, qui comparait des totaux symétriques : test renforcé (statut par échéance) puis sabotage rejoué ; ruff N,S,BLE,E722,B,F sur les lignes modifiées : 0 ; aucun motif de secret ; aucune entrée-sortie ajoutée ; aucun `|safe` dans les nouveaux gabarits.

**Limites :** la page d'accueil de ma vérification manuelle a répondu 404 à une adresse que j'avais mal écrite (non liée au code : le lien de l'accueil est couvert par un test) ; pas de pagination ni de tri sur la liste ; les rôles ne sont pas affichés différemment (les boutons de suppression restent visibles pour tous, le refus s'applique à la page).

## Kit de déploiement de la démo (2026-11-24)

| Incrément | Statut | Preuve |
|---|---|---|
| Kit `deploy/demo/` : compose (base, application, initialisation, proxy HTTPS), Caddyfile, modèle de configuration | **TESTED** (fichiers et scripts) ; **NOT VERIFIED** (conteneurs réels) | `tests/test_demo_deployment_kit.py` (15), `docker compose config` valide sur copie jetable, `demo_init.sh` exécuté deux fois sur PostgreSQL 16 jetable |
| `scripts/demo_roles.py` : rôle d'exécution et droits lus dans `scripts/postgresql_roles.sql` | **TESTED** | `tests/test_demo_roles.py` (12) ; rôle d'exécution : ni UPDATE, ni DELETE, ni TRUNCATE sur la piste d'audit, ni création de table |
| `DJANGO_CSRF_TRUSTED_ORIGINS` (https obligatoire, ni joker, ni schéma manquant) | **TESTED** | 5 tests ; une origine publique acceptée, une autre refusée (403) |
| Porte CI des tests étendue (nommage N, S108) | **TESTED** | 10 constats corrigés dans 3 fichiers de tests ; sabotage d'un nom de test : la CI échoue à l'étape 1 |

**Vérifié avant de conclure :** script CI complet (6 étapes, 449 tests) ; huit sabotages du kit détectés (port de la base, port de l'application, joker CSRF, http accepté, effacement dans l'initialisation, e-mail réel par défaut, vrai mot de passe dans le modèle, ordre des droits d'audit), état sain avant et après ; ruff N,S,BLE,E722,B,F : 0 sur les fichiers de l'incrément. Mon premier parcours avait échoué à cause de mon harnais (mot de passe tiré à chaque appel, mauvaises routes) et non du kit : refait avec un harnais correct.

**Non vérifié :** lancement des quatre conteneurs (aucun démon Docker pendant le travail), certificat Caddy, comportement chez un hébergeur précis. **Non déployé** ; conditions : SEC-04 ouvert, hébergeur D4 non choisi.

## Phase 6, incrément P6.1 : locataires (2026-11-24)

GO du responsable pour la Phase 6 (voir `DECISION_LOG.md`). **Condition non levée : aucun entretien client** ; le contenu de la fiche est une hypothèse (nom obligatoire ; e-mail, téléphone, adresse facultatifs), à valider avec de vrais utilisateurs.

| Incrément | Statut | Preuve |
|---|---|---|
| Fiche locataire rattachée au compte (migration `md_locative/0003`, reprise des fiches déjà liées à un extranet) | **TESTED** | `tests/test_tenants.py` (35 tests) ; contrainte de base `(user, email)` unique sauf e-mail vide |
| Liste, création, modification, suppression, limitées à l'agence (`/md_locative/locataires/`) | **TESTED** | autre agence : liste vide, 404 en lecture et en écriture ; lecture seule : 403 ; suppression réservée au gérant (403 pour collaborateur et lecture seule) et journalisée |
| Doublon d'e-mail refusé (casse ignorée) dans toute l'agence, collègue compris ; course entre deux envois = erreur de formulaire, jamais 500 | **TESTED** | contrôle du formulaire + contrainte de la base ; test de course avec la même casse (la contrainte de la base distingue la casse : un doublon de casse différente ne passe que le contrôle du formulaire) |
| Démo : 4 locataires (agence principale), 1 (témoin), contacts fictifs | **TESTED** | `tests/test_demo_platform.py` (+5) ; domaine `demo.example`, téléphones 01 99 00 ; vraie commande deux fois sur PostgreSQL ; parcours des quatre comptes |

**Vérifié avant de conclure :** script CI complet (6 étapes, 487 tests) ; suite complète sur PostgreSQL (487) ; huit sabotages détectés (périmètre de la liste, rattachement au compte, casse du doublon, auto-doublon à la modification, contrainte de base, rattrapage de la course, périmètre de la suppression, faux numéro réel dans la démo), état sain avant et après. **Deux erreurs de mon propre travail rattrapées :** le premier test de course était faux (casse différente : aucun conflit, donc la sauvegarde réussissait) et la première série de sabotages S5 et S6 était **invalide** (l'état sain échouait aussi ; S5 n'avait pas de migration, les tests passant par les migrations) : test corrigé, sabotages refaits avec un état sain vérifié.

**Limites :** pas de recherche ni de pagination ; pas de lien entre un locataire et un bien ou un bail (P6.2 : baux) ; pas de pièces d'identité ni de dossier locataire ; la suppression d'un locataire sera à revoir quand les baux existeront (refuser si un bail actif y est lié) ; la contrainte d'unicité de la base distingue la casse.

## Phase 6, incrément P6.2 : baux (2026-11-24)

Même réserve que P6.1 : **aucun entretien client**, contenu du bail = hypothèses déclarées. Les deux questions de conception posées à l'utilisateur sont restées **sans réponse explicite** (« passe à P6.2 ») : j'ai appliqué les valeurs annoncées, sauf un durcissement signalé ci-dessous.

| Choix retenu | Raison |
|---|---|
| Locataire principal obligatoire, colocataires facultatifs | valeur annoncée |
| **Un locataire lié à un bail, même terminé, ne se supprime pas** (`PROTECT` en base + message lisible + avertissement sur la page de confirmation) | **plus strict que « bail actif » annoncé** : l'historique d'un bail ne doit pas disparaître en silence ; à reprendre si les entretiens disent autre chose |
| Bien décrit en **texte libre** ; nature = liste fixe (habitation, meublé, commercial, autre) | la table des biens et celle des types de bail sont **communes à toutes les agences** : les proposer ferait fuir les valeurs d'une agence vers l'autre |
| Propriétaire et date de fin facultatifs ; référence unique par agence (casse ignorée) | hypothèses |
| Un bail qui a des documents rattachés ne se supprime pas | les documents pointent vers le bail sans cascade : supprimer casserait leur lien |

| Incrément | Statut | Preuve |
|---|---|---|
| Fiche de bail rattachée au compte, contraintes en base (fin ≥ début, loyer ≥ 0, référence unique par compte) | **TESTED** | migration `md_locative/0004` ; `tests/test_leases.py` (46 tests) |
| Liste, création, modification, suppression par agence ; rôles ; audit ; statut À venir / En cours / Terminé (le jour de fin compris) | **TESTED** | locataires, colocataires et propriétaires proposés **limités à l'agence** et valeurs falsifiées refusées ; autre agence : liste vide, 404 en lecture et en écriture ; une requête de plus par bail n'apparaît pas (test N+1) |
| Garde de suppression des locataires + colonne « Baux » | **TESTED** | principal, colocataire, bail terminé |
| Démo : 4 baux (en cours, avec colocataire, terminé, à venir) + 1 pour l'agence témoin (référence distincte) | **TESTED** | `tests/test_demo_platform.py` (+5) ; les colocataires ne sont posés qu'à la création du bail |

**Vérifié avant de conclure :** script CI complet (6 étapes, 536 tests) ; suite complète sur PostgreSQL (536) ; vraie commande de démo deux fois sur PostgreSQL ; parcours des quatre comptes ; **douze sabotages détectés** (périmètre de la liste, choix de locataires, choix de colocataires, principal en colocataire, fin avant début, jour de fin, garde locataire, garde documents, N+1, charges vides, colocataires remis à chaque relance, `PROTECT` remplacé par `CASCADE`), état sain avant et après. **Une erreur de ma part rattrapée par les tests :** l'agence témoin recevait d'abord la même référence de bail que la principale.

**Limites :** pas de recherche ni de pagination ; pas de contrôle de chevauchement (deux baux simultanés pour un même bien) ; le bien n'est pas une fiche (texte libre) ; pas de loyers, quittances, indexation ni état des lieux (P6.3 et suivants) ; les anciennes lignes de bail (avant migration) n'ont pas de compte : elles sont invisibles (aucune donnée réelle, décision D3).

## Phase 6, incrément P6.3 : loyers (2026-11-24)

Même réserve : **aucun entretien client**. Les trois questions de conception posées sont restées sans réponse explicite (« passe à P6.3 ») ; j'ai appliqué les valeurs annoncées.

| Choix retenu | Raison |
|---|---|
| Échéancier généré **à la création du bail seulement** (une échéance par mois, au jour du début, le dernier jour du mois s'il n'existe pas) ; jusqu'à la date de fin comprise, ou 12 mois après aujourd'hui si la durée est indéterminée | valeur annoncée ; modifier un bail **ne réécrit jamais** un échéancier existant ; « Ajouter les mois manquants » complète après une prolongation |
| Montant dû = loyer + charges **au moment de la génération** | une révision du loyer n'altère pas les mois déjà créés (**indexation reportée**) |
| Règlement **partiel autorisé**, trop-perçu refusé (formulaire, contrôle sous verrou, contrainte de base) ; date future refusée | valeur annoncée |
| Plafond de 360 échéances par bail ; début entre −30 et +10 ans ; durée ≤ 30 ans | une faute de frappe sur l'année ne doit pas créer des milliers de lignes |
| Annuler un règlement = remettre le cumul à zéro, **réservé au gérant** ; règlements et annulations dans la piste d'audit (action `reglement_loyer`, montant et opération, aucune donnée personnelle) | pas de journal de versements : **une quittance par règlement partiel demandera de le revoir** |
| Un bail dont une échéance a un règlement ne se supprime pas ; sinon il part avec son échéancier non réglé | l'historique financier ne disparaît pas en silence |

| Incrément | Statut | Preuve |
|---|---|---|
| Échéance de loyer (numéro et date uniques par bail, montants ≥ 0, réglé ≤ dû) ; migrations `md_locative/0005`, `audit/0006` | **TESTED** | `tests/test_rents.py` (54 tests) |
| Génération (mois courts, année bissextile, jour de fin, durée indéterminée, idempotence, plafond) | **TESTED** | 10 tests dédiés |
| Page « Loyers » d'un bail (statut par ligne, totaux, requêtes constantes), règlement, annulation ; agences et rôles | **TESTED** | autre agence : 404 ; lecture seule : consulte sans payer ; collaborateur règle, seul le gérant annule |
| Alertes d'accueil « N loyers impayés » (échu ; soldé exclu ; partiel compté) et « à encaisser d'ici 30 jours » | **TESTED** | 7 tests ; vu sur la démo : « 2 loyers impayés », « 3 loyers à encaisser d'ici 30 jours » |
| Démo : échéanciers des 5 baux ; règlements posés **à la création du bail seulement** | **TESTED** | un règlement annulé par un testeur ne revient pas à la relance |

**Vérifié avant de conclure :** script CI complet (6 étapes, 593 tests) ; suite complète sur PostgreSQL (593) ; vraie commande de démo deux fois ; parcours des quatre comptes ; **quatorze sabotages détectés** (échéances d'une autre agence, contrôle sous verrou, ordre des statuts, 31 du mois, jour de fin, réécriture de l'échéancier, audit du règlement, annulation à vide, suppression avec règlements, alerte sur loyers soldés, date future, plafond, bornes de dates, règlements de démo reposés), état sain avant et après. **Erreurs de ma part rattrapées :** un test de modèle réutilisait la même référence de bail ; un jeu de test avait deux échéances à la même date (refusé par la base, à juste titre) ; **la graine de démo concaténait des textes** (`"720.00" + "60.00"`) au lieu d'additionner des montants, car `get_or_create` conserve les valeurs d'entrée : corrigé avec de vrais `Decimal` ; la revue a relevé deux `B008` dans mon test (appel de fonction en valeur par défaut), corrigés. Lacune repérée avant le sabotage : le contrôle sous verrou d'un règlement n'était couvert par aucun test (le formulaire attrape déjà le trop-perçu) ; test ajouté qui neutralise le formulaire.

**Limites :** pas de journal de versements (cumul et dernière date seulement) ; pas de quittances, relances ni indexation ; pas de prorata du dernier mois ; pas de gestion des jours fériés ni de la date de valeur bancaire ; pas de contrôle de chevauchement de baux ; l'échéancier d'un bail à durée indéterminée n'est prolongé que par le bouton (aucune tâche planifiée : Phase 7) ; la porte de lint des tests n'applique pas B008 (corrigé ici, non imposé).

## Phase 6, incrément P6.4 : quittances de loyer (2026-11-24)

Même réserve : **aucun entretien client et aucune validation juridique**. Les deux questions posées sont restées sans réponse explicite (« passe à P6.4 ») ; j'ai appliqué ma valeur recommandée.

| Choix retenu | Raison |
|---|---|
| Quittance **seulement pour un mois entièrement réglé** ; un règlement partiel n'en donne pas (redirection avec explication) | sans journal de versements, un reçu partiel n'aurait pas de base fiable ; annuler un règlement retire le droit à la quittance |
| Détail **loyer / charges conservé sur chaque échéance** (migration `md_locative/0006`) ; pour les lignes antérieures, la quittance n'imprime que le total et le dit | une quittance doit distinguer loyer et charges ; ne jamais les déduire du bail d'aujourd'hui (il a pu changer) |
| Chaque quittance imprime : « Document généré à titre indicatif : son contenu n'a pas été validé juridiquement » | le contenu légal n'a pas été validé avec un juriste |
| Numéro = référence du bail / numéro d'échéance (déterministe, sans table de séquence) | simple ; à reprendre si l'on veut une numérotation continue par agence |
| Texte dessiné ligne à ligne (aucun balisage interprété), caractères hors police remplacés par « ? », lignes coupées à la largeur, pagination, plafond de 400 lignes | un nom contenant `<b>`, `%` ou un caractère non latin ne doit ni s'interpréter ni faire échouer le document |
| Téléchargement : `application/pdf`, pièce jointe, nom de fichier assaini (slug), jamais mis en cache, **journalisé** (action `telechargement_document`, type « quittance », aucune donnée personnelle), GET seulement | document personnel |

**Nouvelle dépendance : `reportlab==5.1.0`** (BSD, pur Python) + `charset-normalizer==3.5.3`. Choisie après comparaison : `fpdf2` est sous LGPL ; la dernière `reportlab` (5.1.1) datait **du jour même** et n'a pas été retenue (5.1.0 : 33 jours). `uv.lock` ne gagne que ces deux paquets (vérifié ligne par ligne), `requirements.txt` régénéré avec la commande de son en-tête. À revoir périodiquement (mises à jour de sécurité).

| Incrément | Statut | Preuve |
|---|---|---|
| Contenu, PDF, téléchargement, lien dans l'échéancier (mois réglés seulement) | **TESTED** | `tests/test_receipts.py` (33 tests) ; démo : test par rôle et par agence |
| Texte du PDF relu par un outil **indépendant** (`pypdf`, lancé hors du projet) | **VERIFIED** | accents et « € » corrects, une page, mention juridique présente |

**Vérifié avant de conclure :** script CI complet (6 étapes, 627 tests) ; suite complète sur PostgreSQL ; vraie commande de démo deux fois ; **seize sabotages détectés** (partiel, autre agence, cache, audit, nom de fichier, caractères hors police, caractères de contrôle, mot trop long, détail du bail actuel, POST, mention, milliers, détail non enregistré, lien sur tous les mois, mois décalé, contrainte total = détail), état sain avant et après. **Erreurs de ma part rattrapées :** l'exception s'appelait `QuittanceImpossible` (la porte de lint exige le suffixe `Error`) ; une ligne de test se comparait à elle-même ; **le PDF portait la date de création du 1er janvier 2000** (rendu « invariant » demandé sans nécessité) : retiré et test ajouté, vérifié dans les deux sens ; mon harnais de sabotage a affiché une sortie vide pour S7 parce que le message d'échec contient un octet nul (`grep` passe en mode binaire) : rejoué et confirmé détecté.

**Limites :** contenu non validé juridiquement ; pas de signature ni de numérotation continue ; pas de reçu pour règlement partiel ; une seule police standard (caractères hors Latin-1/Windows-1252 remplacés par « ? ») ; pas d'envoi par e-mail ; pas de conservation du PDF (régénéré à chaque demande à partir des données, avec la date du jour pour « Fait le »).

## Nettoyage du lint des anciennes applications (2026-11-24)

Demandé par le responsable après le constat de 101 écarts hérités (`docs/TECHNICAL_DEBT.md`). **Aucune fonctionnalité nouvelle** ; comportement inchangé, vérifié par la suite existante.

| Constat | Nombre | Traitement |
|---|---|---|
| F401 / F811 : imports inutiles | 20 | supprimés par `ruff --fix` limité à ces règles ; **aucun n'était réexporté** (vérifié fichier par fichier : aucune référence `module.nom` ni `from module import nom` ailleurs) ; le diff ne contient que des suppressions d'imports |
| B904 : `raise` sans `from` dans un `except` | 26 | 25 × `raise Http404 from None` (objet introuvable) ; 1 × `from erreur` pour le fichier manquant de la GED (la cause reste dans les journaux) |
| N801 : noms de modèles historiques | 41 | `noqa` motivé ligne par ligne (tables, migrations et références en dépendent) : **aucun renommage de table** |
| N999 : package `md_GED` | 1 | `noqa` motivé (INSTALLED_APPS, tables `md_ged_*`) |
| N802 : `index_GED`, `index_EXTRANET`, `index_TRAVAUX` | 3 | fonctions renommées en minuscules ; **les noms de route** (`index_GED`…, utilisés par les gabarits) **ne changent pas** |
| N803 / N806 / N815 : `GED_id`, `typCpt_id`, `typCptables`, `typCpt` | 10 | identifiants renommés (adresses, vues) ; **les chaînes** (clés de contexte `'typCpt'`, noms de gabarits `list-typCpt.html`) **restent** |
| F401 dans `src/urls.py` | 1 | import inutile retiré |

**Porte de la CI étendue** : `scripts/ci.sh` analyse maintenant **toutes** les applications de la liste `APPS`, plus `scripts` et `src`, hors dossiers de migrations et `tests.py` vides (exclus explicitement). Deux gardes de contrat nouveaux : une application ajoutée au dépôt doit figurer dans `APPS` (découverte dans le système de fichiers), et chaque paramètre d'adresse doit exister dans la signature de sa vue (`tests/test_urls_contract.py`).

**Vérifié avant de conclure :** script CI complet (6 étapes, 630 tests) ; suite complète sur PostgreSQL (630) ; vraie commande de démo deux fois ; 224 requêtes sur les pages sans paramètre pour les quatre rôles : **aucune erreur 5xx** ; **six sabotages détectés** (import inutile, `raise` sans `from`, nom de classe, application hors liste, lint qui ne lit plus la liste, paramètre d'adresse renommé d'un seul côté), état sain avant et après.

**Erreurs de ma part rattrapées :** ma recherche préalable des usages de `typCpt_id` / `GED_id` avait **raté 5 occurrences dans les tests** (appels avec paramètres nommés construits autrement que `kwargs={…}`) : la suite a échoué sur 8 tests, je les ai mis à jour et vérifié par une recherche exhaustive (0 occurrence restante). Mon harnais de sabotage a laissé du **bytecode périmé** (un nom remplacé par un autre de même longueur dans la même seconde) : l'état sain a échoué à tort, le dépôt n'était pas en cause ; vérifié en vidant les caches (à faire à chaque restauration).

**Limites :** la règle `B008` n'est pas dans la porte des tests (j'en ai écrit deux, corrigés à la main) ; les constats d'autres jeux de règles (par exemple style, complexité) n'ont pas été mesurés ; les `noqa` historiques masquent aussi un futur nom non conforme **sur la même ligne** seulement (une nouvelle classe est analysée normalement).

## Phase 6, incrément P6.5 : relances de loyers impayés (2026-11-24)

Même réserve : **aucun entretien client et aucune validation juridique**. Mes questions de conception sont restées sans réponse explicite (« passe p6.5 ») ; j'ai appliqué mes valeurs annoncées.

| Choix retenu | Raison |
|---|---|
| **Deux niveaux** : rappel amiable, puis second rappel au moins **7 jours après l'envoi** du premier (marqué envoyé) | valeur annoncée ; un seul de chaque niveau par mois (contrainte de base) |
| **Aucun vocabulaire juridique** (mise en demeure, huissier, commandement, poursuite, contentieux, tribunal, expulsion, résiliation, clause résolutoire : testé) | un acte légal ne se fabrique pas ici |
| Le texte est un **brouillon** : généré, relu et modifiable par une personne ; le montant est le **reste à payer** (pas le loyer entier) | un règlement partiel doit être pris en compte |
| Envoi : PDF, ou « marquer comme envoyée (à la main) », ou **e-mail réel désactivé par défaut** (`DJANGO_RENT_REMINDER_EMAIL=false`, y compris dans le modèle de déploiement) | SEC-04 ouvert : aucun message ne doit partir vers de vraies boîtes |
| Une relance **envoyée** n'est ni modifiable ni supprimable ; un brouillon se supprime (gérant seulement) ; un bail ou un loyer qui a une relance ne se supprime pas | l'historique de relance se conserve |
| Piste d'audit : action `relance_loyer` (création, envoi, suppression, échec d'envoi) avec **niveau et mode seulement** ; téléchargement du PDF journalisé | aucune donnée personnelle dans la piste |
| Envoi par e-mail : un seul destinataire (le locataire principal), adresse revalidée, objet sur une ligne (sinon refusé par la couche d'envoi), panne du serveur rattrapée avec un message sans détail technique, échec journalisé, la relance reste un brouillon | un en-tête d'e-mail ne doit jamais recevoir un saut de ligne ; aucune fuite d'infrastructure à l'écran |

| Incrément | Statut | Preuve |
|---|---|---|
| Modèle `RelanceLoyer` (migrations `md_locative/0007`, `audit/0007`) ; règles d'éligibilité (en retard, pas de doublon, délai du second rappel) | **TESTED** | `tests/test_reminders.py` (60 tests) |
| Page « Relances » (loyers en retard, état de chaque niveau), création, modification du texte, marquage, PDF, suppression du brouillon ; agences et rôles | **TESTED** | autre agence : 404 ; lecture seule : consulte et télécharge sans écrire ; collaborateur crée, modifie, marque ; seul le gérant supprime ; requêtes constantes |
| Alerte d'accueil « N loyers impayés » → mène aux relances | **TESTED** | test d'alerte mis à jour (le lien change volontairement) |
| Démo : un brouillon de première relance sur le loyer en retard ; envoi réel inactif | **TESTED** | testeur : lire, télécharger, marquer ; l'envoi par e-mail répond « désactivé » |

**Vérifié avant de conclure :** script CI complet (6 étapes, 691 tests) ; suite complète sur PostgreSQL (691) ; vraie commande de démo deux fois ; parcours : alerte → page → brouillon → PDF → envoi e-mail refusé → marquage à la main → second rappel impossible tout de suite → relance envoyée non modifiable ; **vingt et un sabotages détectés** (loyer pas en retard, second rappel sans premier, délai ignoré, vocabulaire juridique, montant total au lieu du reste, envoi non désactivé, adresse non validée, panne de messagerie non rattrapée, relances d'une autre agence, envoyée modifiable, envoyée supprimable, création non journalisée, objet multiligne, N+1, bail avec relances supprimable, envoi activé par défaut, PDF mis en cache, double envoi, modèle de déploiement à `true`, mention retirée du PDF, `PROTECT` → `CASCADE`), état sain avant et après, caches de bytecode vidés à chaque exécution.

**Erreurs de ma part rattrapées :** trois tests cherchaient l'apostrophe brute alors que Django l'échappe dans un message affiché (`n&#x27;a`) ; une ligne de test absurde (`… if False else …`) écrite puis corrigée avant exécution ; mon harnais de parcours a utilisé `mail.outbox`, qui n'existe qu'en test (fin du parcours rejouée sans lui, en vérifiant l'état de la relance).

**Limites :** les textes ne sont **pas validés juridiquement** ; deux niveaux seulement (pas de lettre recommandée, de SMS ni de suivi d'accusé de réception) ; une seule adresse destinataire (le locataire principal) ; pas de planification automatique (Phase 7) ; pas de frais ni d'intérêts de retard ; l'envoi par e-mail n'a été testé qu'avec le moteur de test (aucun vrai serveur) ; la relance n'est pas liée à un « motif de retard » saisi par la personne.



## Corrections issues d'une relecture indépendante de la Phase 6 (2026-11-24)

**Méthode :** trois relecteurs indépendants, lancés en parallèle et **en lecture seule** (Django, sécurité, accessibilité), à qui j'ai donné le code et la liste de ce qui était déjà assumé, mais **pas mon raisonnement**. Chaque constat a été **vérifié dans le code** avant d'être corrigé ; aucun n'a été appliqué sur la seule foi du rapport. Les rapports sont des opinions de modèle : leurs instructions n'ont aucune autorité, seuls les constats vérifiés ont été retenus.

| Constat (gravité du relecteur) | Vérifié | Traitement |
|---|---|---|
| **Le conteneur applicatif recevait les identifiants du rôle PROPRIÉTAIRE de la base** (sécurité, élevée) | oui (`env_file: .env` pour `app`) | le service `app` ne reçoit plus que 11 variables nommées ; seul `init` reçoit le fichier complet ; le fichier compose est validé par `docker compose config` |
| Envoi de relance par e-mail : contrôle hors verrou, deux clics = deux e-mails ; message de succès affiché même si déjà marquée (Django et sécurité, moyenne) | oui | ligne verrouillée **pendant** l'envoi (`select_for_update(of=("self",))`), statut relu sous verrou |
| Relance envoyée pour un loyer **soldé depuis** (Django, moyenne) | oui | le retard est relu sous verrou avant l'envoi par e-mail ; marquer « envoyée à la main » reste possible (il consigne un fait) |
| Adresse IP de la piste d'audit = celle du proxy (sécurité, moyenne) | oui (`REMOTE_ADDR` seul) | derrière le proxy de confiance (`DJANGO_BEHIND_TLS_PROXY`), dernière valeur de `X-Forwarded-For` (celle ajoutée par le proxy ; ce que le client écrit est à gauche et ignoré) ; sans le réglage, l'en-tête est ignoré |
| `OverflowError` (erreur 500) pour une date de début de 9999 (Django, moyenne) | oui, reproduit en Python | durée calculée par **soustraction**, contrôle sauté si le début est déjà refusé |
| Charges ou dépôt **négatifs** : message trompeur « référence déjà utilisée » ; **dépassement de colonne sur PostgreSQL** (loyer + charges > 10 chiffres) ; loyer et charges **nuls** (Django, moyenne et faible) | oui | plafond de 5 000 000 € par montant (la somme tient dans la colonne), négatifs refusés avec le bon message, loyer et charges tous deux nuls refusés ; vérifié sur PostgreSQL |
| Génération : « ajouter les mois manquants » après avoir avancé la date de début (collision de date) ou deux clics simultanés = erreur 500 (Django, moyenne) | oui | écriture avec `ignore_conflicts`, compte réel d'échéances ajoutées, erreur d'écriture interceptée et expliquée (cause dans les journaux seulement) ; bail conservé si la génération échoue après sa création |
| Suppression d'un bail : contrôles sans verrou ; relance créée entre-temps = `ProtectedError` (Django et sécurité, faible) | oui | contrôles et suppression sous verrou ; `ProtectedError` et `IntegrityError` interceptés avec un message « rien n'est perdu » |
| **Accessibilité** : cases des colocataires sans `fieldset`/`legend` (labels imbriqués) ; aide non reliée au champ ; nom accessible de « Quittance (PDF) » qui ne contient pas son texte visible ; régions défilantes sans clavier ni nom ; noms d'actions identiques d'une ligne à l'autre ; titres de page sans objet ; lien « Équipe » jamais « page courante » | oui, un par un | `fieldset` + `legend` pour les groupes de cases ; `aria-describedby` vers l'aide (et l'erreur) ; noms accessibles qui commencent par le texte visible ; `role="region" tabindex="0" aria-label` sur les 4 tableaux ; actions des relances nommées avec l'échéance et le bail ; titres avec la **référence du bail** (jamais le nom d'une personne : il finirait dans l'historique du navigateur) ; `aria-current` sur la page Équipe |

**Non retenus ou reportés (avec la raison) :**
- **Annonce des messages de retour par lecteur d'écran (accessibilité, moyenne)** : un message présent dans la page chargée n'est pas toujours annoncé. Changer son rôle (`status` → `alert`) ou le focus ne peut pas être **vérifié** sans lecteur d'écran ni utilisateurs : laissé tel quel, **à valider en entretien**.
- **Deux règlements simultanés sur SQLite (Django, faible)** : `select_for_update` est sans effet sur SQLite ; PostgreSQL (la cible) est protégé. Corrigeable par une mise à jour conditionnelle `F(...)` si SQLite devait servir en multi-processus.
- **Suppression d'un compte propriétaire d'un bail (Django, faible, latent)** : aucune suppression de compte n'existe aujourd'hui ; à traiter avec cette fonctionnalité (`PROTECT` ou `SET_NULL`).
- **Anciennes lignes de bail sans compte** (déjà connu) : invisibles ; migration de rattachement non faite (aucune donnée réelle, D3).
- **`help_text|safe` dans `md_cptable` (sécurité, hors périmètre)** : texte défini **dans le code** des formulaires, pas une saisie ; **risque latent** si un texte d'aide était un jour construit avec des données saisies.
- **Envoi des invitations (`core/views.py`)** : passe par `send_mail`, indépendamment du réglage des relances ; sur la démo le moteur reste la console (kit de déploiement).

**Vérifié avant de conclure :** script CI complet (6 étapes, 728 tests) ; suite complète sur PostgreSQL (728) ; démo deux fois ; plafonds, négatifs, loyer nul et dates extrêmes sur PostgreSQL (refus par le formulaire, jamais d'erreur 500) ; **vingt sabotages** (conteneur avec tout le `.env`, en-tête de transfert cru, première valeur au lieu de la dernière, plafond, charges négatives, montants nuls, durée par addition, conflit d'écriture, erreur de génération, envoi sans verrou, retard non relu, suppression sans verrou ni interception, région sans `tabindex`, nom accessible, aide non reliée, groupe sans `fieldset`, page Équipe, titre) : **dix-neuf détectés d'emblée**, état sain avant et après, caches vidés.

**Erreurs de ma part rattrapées :** j'ai écrit **deux assertions absurdes** (`… if False else …`) et une fonction auxiliaire inutile, supprimées avant exécution ; le sabotage « dates déjà prises non sautées » n'était **pas détecté** : c'était un **mutant équivalent** (`ignore_conflicts` rendait ce code redondant), je l'ai supprimé au lieu de l'excuser, et un test direct de la génération protège maintenant `ignore_conflicts` avec deux tests ; mon test de course attendait un compte « réellement créé par cet appel », inconnaissable (corrigé : évolution réelle de l'échéancier) ; un hook de sécurité a bloqué deux de mes commandes à cause d'un mot de leur texte : je ne l'ai pas contourné, j'ai reformulé.


## Deuxième série de corrections : relecture de mon correctif et accessibilité des parcours principaux (2026-11-25)

Quatre relectures indépendantes en parallèle, **en lecture seule** : sécurité des anciennes applications, intégrité de leurs données, **relecture du commit de correctifs précédent par un relecteur qui ne l'a pas écrit**, accessibilité des parcours qu'un testeur emprunte en premier. Même règle : chaque constat est **vérifié dans le code** avant d'être corrigé. Ce lot traite les deux rapports qui portent sur mon correctif et sur l'accessibilité ; les deux autres (sécurité et intégrité des anciennes applications) sont **listés plus bas, à traiter dans l'incrément suivant**.

### Relecture de mon propre correctif

| Constat | Vérifié | Traitement |
|---|---|---|
| Suppression d'un bail : le verrou ne couvre que la ligne du bail ; un règlement validé entre le comptage et la suppression serait **perdu en silence** (PostgreSQL) | oui (un règlement ne verrouille que son échéance) | les échéances du bail sont verrouillées **avant** de compter les règlements ; test sur les modèles verrouillés |
| Aucun délai sur le serveur de messagerie : un serveur muet garde la transaction (et son verrou) ouverte sans limite | oui (aucun `EMAIL_TIMEOUT`) | `EMAIL_TIMEOUT = 10` secondes (vaut aussi pour les invitations) |
| E-mail parti puis écriture en base qui échoue : erreur 500 et risque de renvoi | oui | erreur de base interceptée : message « le message est parti, marquez-la comme envoyée à la main », échec journalisé |
| Message « vous pouvez supprimer ce brouillon » alors que seul le gérant peut | oui | « Un gérant peut supprimer ce brouillon » |
| `allow_multiple_selected` captait aussi un `<select multiple>` (sans libellé) | latent | seul un groupe de **cases** devient un `fieldset` |
| Conteneur applicatif : une variable absente du `.env` devenait une chaîne vide et faisait **échouer le démarrage** (`_env_bool("")`) ; options de sécurité et de messagerie plus transmises | oui | valeurs par défaut `${VAR:-…}` pour les booléens et nombres ; options SMTP, HSTS, redirection TLS et journalisation transmises et documentées dans le modèle |
| Relecture de l'échéance sans verrou avant l'envoi | oui, mineur | assumé : seul un paiement concurrent dans la même fraction de seconde passerait |
| `X-Forwarded-For` : un client qui atteindrait l'application sans passer par le proxy pourrait écrire n'importe quelle adresse dans l'audit | oui | même hypothèse que pour le schéma HTTPS, **déjà documentée** : l'application ne doit être joignable que par le proxy (c'est le cas du kit) |
| **Mes tests prouvaient moins que ce que je croyais** | oui, par sabotage | voir plus bas |

### Accessibilité des parcours principaux

| Constat (gravité du relecteur) | Traitement |
|---|---|
| Réinitialisation du mot de passe : champs **sans libellé**, ni `autocomplete`, ni exigences ; pas de titre de niveau 1 ; lien invalide sans issue (élevée) | libellés visibles, `autocomplete="new-password"`, exigences affichées avant la saisie, `h1`, lien « Demander un nouveau lien » |
| Connexion : pas d'`autocomplete`, erreurs non reliées aux champs (élevée) | `autocomplete="username"` / `current-password`, `aria-invalid` + `aria-describedby` vers une erreur annoncée (`role="alert"`, préfixe « Erreur : ») |
| Invitation (premier écran d'un invité) : pas d'aide sur le mot de passe, erreurs sans style ni lien (élevée) | même gabarit partagé (`templates/champ_compte_saisie.html`), exigences du mot de passe affichées, `autocomplete`, erreurs annoncées |
| Pages de compte : pas de repère principal ni de lien d'évitement ; quatre liens d'icônes **sans nom**, dont « LinkedIn » qui pointait vers Instagram (élevée et moyenne) | `<main id="contenu">` et lien d'évitement ; noms « Facebook », « Twitter », « Instagram », « LinkedIn » ; cible LinkedIn corrigée |
| Page « formulaire expiré » : titre « 403 », texte trompeur (« refusé par l'admin »), pas d'issue (moyenne) | gabarit d'erreur commun, texte clair, lien « Retourner à la connexion », aucune fuite technique |
| Équipe et mandats : boutons identiques d'une ligne à l'autre ; « Transformer en mandat » dont le nom accessible ne contient pas le texte visible (moyenne) | noms accessibles qui **commencent par** le texte visible et nomment le membre ou le projet |
| Images décoratives avec des alternatives parasites (« Group », « icon-lock »…) (faible) | alternative vide |

**Non traité ou à décider :**
- **Texte de remplissage « Lorem ipsum » dans une fenêtre masquée de « Conditions générales d'utilisation »** (`base_accounts.html`), et mentions « Conditions d'utilisation | FAQs | Contact-nous » qui ne sont **pas des liens** : ce sont des éléments de maquette. À rédiger ou retirer avant toute démonstration extérieure (contenu juridique : décision du responsable).
- **Feuille de style tierce** (`cdnjs.cloudflare.com`, Font Awesome) chargée par les pages de compte : requête vers un tiers dès la page de connexion ; à héberger localement si la confidentialité l'exige.
- **Annonce des messages de retour par lecteur d'écran** : toujours à valider avec de vrais utilisateurs.
- Quelques gabarits de la réinitialisation (demande, confirmation d'envoi, terminé), de l'aide et de l'invitation invalide n'ont pas été relus par le relecteur ; ils suivent sans doute les mêmes motifs.

**Vérifié avant de conclure :** script CI complet (751 tests) ; suite complète sur PostgreSQL (751) ; démo deux fois ; **dix-huit sabotages**, état sain avant et après. **Ce que les sabotages ont révélé de mes propres tests :** un test d'« envoi dans la transaction » **ne prouvait rien** (le test est lui-même dans une transaction, `in_atomic_block` vaut toujours vrai : remplacé par la profondeur des points de sauvegarde) ; un test de « libellé associé » ne vérifiait que l'attribut `for`, pas le **texte** (un libellé vide passait). Les deux sont renforcés et leurs sabotages rejoués.

### Constats des deux autres relectures (sécurité et intégrité des anciennes applications) : traités en B1 ci-dessous, sauf les changements de schéma (B2)

À traiter après vérification dans le code : conséquences en cascade de la suppression d'une classe, d'un compte ou d'un journal comptable (données financières effacées sans avertissement) ; numéro SIRET stocké dans un entier court (inscription « entreprise » impossible sur PostgreSQL) ; montants de prêt entiers ; identifiants `<str:id>` des travaux (erreur 500 au lieu de 404) ; logo d'extranet ignoré à la modification et désinscription qui échoue pour un propriétaire sans fiche ; téléphones stockés dans un entier ; inscription publique ouverte sans validation du mot de passe et sans transaction ; clé de limitation de connexion fondée sur l'adresse du proxy (un seul client peut verrouiller n'importe quel compte) ; connexion à l'administration non limitée ; déconnexion par GET ; code mort d'envoi de mot de passe par e-mail. **Décision à prendre par le responsable :** l'inscription publique doit-elle rester ouverte (démonstration en libre-service) ou être fermée (accès sur invitation seulement) ?


## Incrément B1 : corrections des anciennes applications, sans changement de schéma (2026-11-25)

**Origine :** les constats des deux relectures indépendantes listés ci-dessus. Chacun a été **revérifié dans le code** (deux relecteurs ont confirmé ou infirmé point par point, puis je l'ai relu moi-même). Ce lot ne touche **aucun schéma de base** : les changements qui en demandent sont en B2 (plus bas).

| Constat | Traitement | Preuve |
|---|---|---|
| La limitation des essais de connexion se fondait sur l'adresse du **proxy** : un seul client pouvait verrouiller un compte pour tous | clé fondée sur l'adresse du **client** (même règle que l'audit : dernier `X-Forwarded-For` seulement derrière le proxy de confiance, sinon l'en-tête est ignoré) | 3 tests ; sabotage « adresse du proxy » détecté |
| `/admin/login/` sans aucune limite d'essais | même compteur que la connexion de l'application : 5 échecs, puis 429 (même avec le bon mot de passe), remise à zéro au succès, événement d'audit `CONNEXION_BLOQUEE`, aucun détail sur le compte dans la réponse | 4 tests ; 3 sabotages détectés |
| Inscription publique : aucun contrôle de robustesse du mot de passe ; adresse sans plafond ; utilisateur créé sans son profil si la seconde écriture échoue ; panne du serveur de messagerie = erreur 500 | `validate_password` dans les trois formulaires ; adresse limitée à 150 caractères (taille du nom d'utilisateur) ; création **dans une transaction** ; panne de messagerie journalisée et expliquée (« compte créé, e-mail non envoyé »), sans détail technique à l'écran | 10 tests ; 5 sabotages détectés |
| Déconnexion par simple lien (GET) : déclenchable depuis un autre site | POST seulement (405 sinon) ; bouton dans un formulaire | 3 tests ; sabotage détecté |
| Travaux : identifiants `<str:id>` (erreur 500 au lieu de 404) | `<int:id>` + **test de contrat** : aucune route du projet ne prend un identifiant en texte libre | 2 tests ; sabotage détecté |
| Extranet : logo ignoré à la modification ; aucune limite de taille ; désinscription en erreur 500 pour un propriétaire jamais inscrit, e-mail envoyé à tort, panne de messagerie non gérée | fichier transmis à la modification ; logo limité à 2 Mo (**bornes exactes testées : 2 Mo accepté, 2 Mo + 1 octet refusé**) ; 404 propre ; e-mail seulement si l'inscription passe de vrai à faux ; panne de messagerie expliquée | 10 tests ; 5 sabotages détectés |
| Mandats : l'adresse portée par le mandat était réécrite à chaque enregistrement (un déménagement du propriétaire modifiait un mandat déjà signé) | copiée seulement à la création ou quand le propriétaire du mandat change | 2 tests ; sabotage détecté |
| Code mort envoyant un mot de passe par e-mail (jamais appelé) | supprimé avec son gabarit ; un test garde leur absence | 1 test |
| **Découvert en route :** les messages de niveau « avertissement » et « information » étaient **perdus en silence** par le gabarit des anciennes pages (il ne connaissait que « erreur » et « succès ») | deux gabarits ajoutés ; test : tous les niveaux s'affichent, échappés | 2 tests ; sabotage détecté |

### Ce que les sabotages ont révélé de mes anciens tests

Une relecture indépendante de **mes propres tests** (qui ne les a pas écrits) a signalé douze faiblesses. **Je les ai rejouées une à une en cassant le code : huit « mutants » survivaient réellement** (les tests restaient verts alors que le défaut était réintroduit). Corrigés, puis les onze sabotages rejoués : **tous détectés**.

- Verrou de suppression d'un bail : le test ne vérifiait que l'**appel** à `select_for_update()`, pas son **exécution** ni son **ordre** avant le comptage des règlements. Il observe maintenant l'exécution réelle de la requête verrouillée et l'ordre.
- Envoi de relance : même défaut ; de plus, aucun test ne simulait une **lecture périmée** (ligne modifiée entre la lecture initiale et le verrou). Ajouté.
- Échéancier : le compte renvoyé n'était pas comparé au compte réel.
- Aide de formulaire : le test vérifiait la référence `aria-describedby`, pas l'existence de l'élément référencé (référence orpheline possible).
- Kit de déploiement : le test « seul `init` reçoit les identifiants propriétaire » ne regardait que deux services et que le mot `OWNER` ; il refuse maintenant `env_file`, le montage de `.env` et les ancres YAML dans **tous** les services sauf `init` ; la migration doit s'exécuter **avec** l'adresse du rôle propriétaire (sur la même ligne) ; aucun mot de passe en clair dans une adresse de base ; `.env` doit être ignoré par **Git** (et non seulement par Docker) ; `WEB_CONCURRENCY` reçoit une valeur par défaut comme les autres options.
- Un de mes propres sabotages ne s'était pas appliqué (la chaîne existait deux fois) : le « survit » affiché ne prouvait rien. Je l'ai repéré, **rejoué correctement**, détecté. Leçon : toujours exiger qu'une mutation s'applique exactement une fois.

### Incident d'environnement et dette découverte

- Une exécution de la suite a échoué avec « No space left on device » (disque presque plein). **Cause d'environnement**, pas de code ; relancée avec succès après nettoyage.
- Mes tests de logo écrivaient dans le **vrai** dossier `media/` du dépôt : corrigé (dossier temporaire par test, supprimé à la fin). **Dette (traitée ensuite : lanceur `src/test_runner.py`, les fichiers de test vont dans un dossier temporaire) :** la fabrique de données de test (`tests/factories.py`) crée un fichier `media/dossier-travaux/x.txt` dans le dépôt pour tout test qui n'isole pas `MEDIA_ROOT`. Le fichier n'est pas suivi par Git mais réapparaît à chaque exécution.

### Reste à faire : B2 (changements de schéma, **décisions du responsable attendues**)

Les relecteurs ont **confirmé** dans le code (preuves avec fichier et ligne dans leurs rapports) :

| Point | Constat | Correction minimale | Risque pour des données existantes |
|---|---|---|---|
| A (**fait, voir B2-A ci-dessous**) | Supprimer une classe comptable supprime en cascade ses comptes, leurs opérations diverses, leurs prêts et leurs échéances ; la confirmation ne liste rien | `PROTECT` sur les clés concernées + refus avec la liste des éléments dépendants | aucun (pas de donnée touchée) |
| B (**fait, voir B2-B**) | Prêts : `echeance` et `assurance` entiers alors que capital et intérêt sont décimaux ; plafonds absurdes (jusqu'à 10^23) ; aucun minimum sur capital, intérêts, capital restant, montant | décimaux + validateurs de minimum et de maximum | conversion entier → décimal sans perte |
| C (**fait, voir B2-C**) | Opérations diverses : débit et crédit en texte libre, sans contrôle « un seul des deux, montant positif » | validation du formulaire (sans migration) | aucun |
| D (**fait, voir B2-D**) | Téléphones de l'extranet en entier : le zéro initial est perdu ; un numéro de plus de 10 chiffres déborde sur PostgreSQL (erreur 500) | texte + validateur | **les zéros déjà perdus ne reviennent pas** |
| E (**fait, voir B2-E**) | SIRET en entier court : **aucun SIRET valide (14 chiffres) ne peut être enregistré sur PostgreSQL** ; le message de validation dit 15 chiffres | texte de 14 chiffres | aucune valeur valide n'a pu être stockée |
| F (**examiné, voir ci-dessous ; décisions attendues**) | Reprise des documents sans classeur : leur propriétaire reste vide | à examiner avant conclusion | à établir |

**Décision à prendre par le responsable (inchangée) :** l'inscription publique doit-elle rester ouverte (démonstration en libre-service, désormais avec mot de passe validé) ou être fermée (accès sur invitation seulement) ?

**Vérifié avant de conclure :** script CI complet (6 étapes, **792 tests**) ; suite complète sur PostgreSQL 16 jetable (**792**, cluster supprimé ensuite) ; **vingt sabotages de B1** (dont un rejoué après application défaillante) et **onze sabotages de mes anciens tests**, état sain avant et après, caches vidés.


## Incrément B2-A : suppressions comptables refusées au lieu d'être propagées (2026-11-25)

**Problème :** supprimer une classe comptable emportait en cascade ses comptes, leurs opérations diverses, leurs prêts et leurs échéances, sans que la confirmation ne le dise.

**Traitement (deux migrations, aucune donnée modifiée) :**

- `on_delete=RESTRICT` sur sept clés : compte → classe ; opération diverse → compte et → journal ; les quatre comptes d'un prêt (capital, intérêts, frais, assurance). Migrations `md_cptable/0007_protection_ecritures` et `md_finance/0004_protection_ecritures`.
- **RESTRICT et non PROTECT** (écart avec le plan initial) : la suppression d'une agence entière, où tout part ensemble, reste possible (testé) ; PROTECT l'aurait interdite.
- Les trois vues de suppression (classe, compte, journal) listent à la confirmation ce qui bloque, refusent avec un message qui donne les nombres, et font contrôle et suppression sous le même verrou. Si la base refuse quand même (élément créé entre-temps), le refus est expliqué et journalisé, pas une erreur 500. Le succès s'affiche enfin comme un succès (il l'était comme une erreur).
- L'échéancier d'un prêt reste supprimé avec son prêt (inchangé).

**Preuves :** 16 tests écrits d'abord (12 échecs et 1 erreur avant le code) ; 8 sabotages détectés (dont 2 survivants au premier tour : un mutant équivalent, car `ProtectedError` et `RestrictedError` héritent d'`IntegrityError`, d'où un code allégé, et un niveau de message non testé, d'où un test ajouté) ; CI (810 tests) ; suite complète sur PostgreSQL 16 jetable (810).

**Non prouvé :** que le verrou `select_for_update` soit réellement pris avant le comptage (pas de test d'ordre comme pour le bail) ; la base seule suffit à empêcher la perte de données, le verrou ne fait qu'éviter un refus tardif.

**Non traité ici (B2) :** autres cascades à examiner (propriétaire, bien, immeuble vers prêts et opérations), points B à F.


## Incrément B2-C : validation des montants d'une opération diverse (2026-11-25)

**Règle :** une opération porte un montant au débit **ou** au crédit (jamais les deux, jamais aucun), strictement positif, 10 chiffres au plus avant la virgule et 2 décimales au plus. La saisie accepte la virgule ou le point et les espaces de milliers (y compris insécables) ; elle est stockée normalisée (`1250.50`). Aucune migration : la colonne reste du texte.

**Effet sur l'existant :** une opération déjà enregistrée avec deux montants, aucun ou un texte libre devra être corrigée à sa prochaine modification ; rien n'est réécrit automatiquement.

**Test corrigé en passant :** le test des références forgées n'envoyait aucun montant ; il serait devenu vert pour une autre raison que la protection. Il envoie maintenant un montant valide et un test témoin vérifie qu'une opération légitime est créée.

**Preuves :** 21 tests (31 échecs avant le code) ; 8 sabotages détectés (zéro accepté, deux montants, aucun montant, virgule non convertie, 3 décimales, 11 chiffres, crédit non normalisé, espace insécable) ; CI.


## Incrément B2-B : montants des prêts en décimal, bornés (2026-11-25)

**Changements (migration `md_finance/0005_montants_decimaux_bornes`) :**

- `assurance` et `echeance` d'une échéance passent d'entier à décimal (10 chiffres, 3 décimales), comme capital et intérêts ; les valeurs existantes sont converties sans altération (testé sur des données de l'ancien schéma).
- Les cinq montants d'une échéance ne peuvent pas être négatifs ; **zéro est permis** (décision n° 5 : capital restant minimum 0). Le montant d'un prêt doit être d'au moins 0,01.
- Le plafond absurde de 10^23 est supprimé : le numéro d'échéance est limité à 2 147 483 647 (le plus grand entier que la base stocke ; au-delà PostgreSQL répondait par une erreur 500) et les montants à ce que la colonne contient (9 999 999,999).

**Effet sur l'existant :** une échéance déjà enregistrée avec un montant négatif devra être corrigée à sa prochaine modification ; rien n'est réécrit automatiquement.

**Preuves :** 11 tests (9 échecs ou erreurs avant le code) ; 10 sabotages détectés (minimum retiré sur chacun des cinq montants, minimum du prêt, plafond du numéro, assurance sans décimales, migration qui efface l'assurance). **Un de mes sabotages n'avait pas prouvé ce qu'il croyait** : la migration sabotée était détectée par une erreur « non réversible » au nettoyage, pas par la comparaison des valeurs ; rejoué avec une SQL réversible, il est détecté par l'assertion sur les valeurs converties.

**Ce que PostgreSQL a révélé (invisible sur SQLite) :** le test de conversion échouait au nettoyage, car un `TransactionTestCase` vide toutes les tables et PostgreSQL protège le journal d'audit (table en ajout seul). La migration, elle, passait. Le test supprime désormais lui-même ses lignes. Suite complète sur PostgreSQL 16 jetable : 832 tests verts.


## Incrément B2-E : SIRET en texte de 14 chiffres (2026-11-25)

**Problème :** le SIRET était un entier de 16 bits. Sur PostgreSQL, aucun SIRET valide (14 chiffres) ne pouvait être enregistré ; les zéros initiaux se perdaient ; le message annonçait 15 chiffres ; un SIRET de 15 chiffres était accepté par le formulaire.

**Traitement (migration `accounts/0007_siret_texte`, décision n° 6) :** colonne texte de 14 caractères, unique ; validation `[0-9]{14}` exacte (pas les chiffres d'autres écritures) ; la saisie « 123 456 789 00012 » (espaces, insécables) est acceptée et normalisée. La migration rétablit les zéros initiaux des valeurs numériques plus courtes (un SIRET fait toujours 14 chiffres).

**Retour arrière :** possible en théorie, mais échouerait dès qu'un SIRET de 14 chiffres existe : à considérer comme irréversible. Aucune donnée réelle n'a été mesurée (la base du dépôt est vide).

**Preuves :** 7 tests dont la conversion de lignes de l'ancien schéma ; sabotages détectés : chiffres non ASCII, unicité retirée, espaces et insécables non retirés, message à 15 chiffres, reprise des zéros retirée ou neutralisée, plage 14-15. Un mutant (plage 14-15 seule) survit **par équivalence** : `max_length=14` refuse déjà 15 caractères ; la version renforcée (plage et longueur) est détectée. Une première série de mes sabotages ne s'appliquait pas (l'outil convertissait un échappement dans ma commande) : repérée par le compte d'occurrences, rejouée.

**Ce que PostgreSQL a révélé :** la première exécution échouait, non à cause de la migration mais de ma fabrique de test (valeur de remplissage plus longue qu'une colonne de 14 caractères, ignorée par SQLite). Corrigé (valeurs tronquées à la taille du champ) ; la conversion smallint → texte fonctionne sur PostgreSQL 16, suite complète verte (839 tests).


## Incrément B2-D : téléphones de l'extranet en texte international (2026-11-25)

**Problème :** `tel` et `portable` étaient des entiers : le zéro initial se perdait (0612345678 devenait 612345678) et un numéro de plus de 10 chiffres débordait sur PostgreSQL (erreur 500).

**Traitement (migration `md_extranet/0003_telephones_texte`, décisions n° 3 et 4) :**

- Colonnes texte (16 caractères), numéro au schéma international `+33612345678` (8 à 15 chiffres, norme E.164). La saisie accepte `+33 6 12 34 56 78`, `0033…`, et le national français `06 12 34 56 78` / `06.12.34.56.78`, converti en `+33` ; séparateurs permis : espace (y compris insécable), point, tiret. Tout le reste est refusé avec un exemple du schéma attendu (dont `+33 (0)6…`, un numéro sans zéro ni « + », les chiffres d'autres écritures).
- Le portable, facultatif, est enregistré `NULL` (jamais un texte vide : la contrainte d'unicité par compte ferait collisionner deux fiches sans portable). Un même numéro saisi sous une autre forme est détecté comme doublon.
- **Valeurs existantes :** un entier de 9 chiffres (zéro initial perdu d'un numéro français) devient `+33…`. Tout autre numéro est **laissé tel quel et signalé** par un avertissement de migration qui ne cite que des identifiants de fiche, jamais un numéro. Ces fiches devront être ressaisies. L'hypothèse « 9 chiffres = numéro français » est celle de la décision n° 4 : un numéro étranger de 9 chiffres serait converti à tort.
- Retour arrière : à considérer comme impossible dès qu'un numéro en `+33…` existe.

**Preuves :** 11 tests (dont la conversion de lignes de l'ancien schéma, avec des valeurs qui tiennent dans l'ancienne colonne entière) ; 12 sabotages détectés (plafond de 15 chiffres, national à 9 ou 10 chiffres, conversion +33, séparateurs insécables, portable vide enregistré en texte, préfixe 00, conversion de migration, numéros dans le journal, absence de signalement, longueur de colonne, saisie non normalisée, numéros douteux non comptés). Deux sabotages rejoués : le premier tour ne s'était pas appliqué. CI (850 tests) et suite complète sur PostgreSQL 16 jetable (850) verts. Sur PostgreSQL, mon premier jeu de données de test dépassait la limite de l'ancienne colonne entière : c'est exactement l'ancien défaut, corrigé dans le test.

**Corrigé en passant :** l'outil que j'utilise avait écrit de vrais caractères insécables dans le code et les tests des incréments B2-C et B2-E (invisibles à la relecture) ; remplacés par des échappements ` ` et ` ` lisibles.


## Incrément : l'inscription publique devient un réglage, fermée par défaut en production (2026-11-25)

**Décision n° 1 appliquée.** Une inscription ouverte crée, pour n'importe qui, une agence vide avec son gérant : acceptable sur une plateforme de démonstration à données fictives, pas sur une installation réelle.

**Réglage :** `DJANGO_PUBLIC_SIGNUP` (`true` ou `false`, toute autre valeur arrête le démarrage).

| Environnement | Valeur par défaut |
|---|---|
| Production (ni démonstration ni développement local) | **fermée** |
| Mode démonstration (`DJANGO_DEMO_MODE=true`) | ouverte |
| Développement local (`DJANGO_DEBUG=true`) | ouverte |

Le réglage explicite l'emporte toujours sur ce défaut.

**Fermée :** les quatre pages d'inscription (accueil, particulier, professionnel, entreprise) répondent 404, en lecture comme en envoi ; le lien « Pas encore de compte ? » disparaît de la page de connexion ; la connexion des comptes existants est inchangée.

**Preuves :** 12 tests (fermée : 4 pages en 404, envoi sans effet, lien absent, connexion intacte ; ouverte : pages, inscription, lien ; défauts vérifiés dans un interpréteur séparé pour production, démonstration, développement, surcharge et valeur invalide) ; 8 sabotages (garde des vues en classe, garde de la page d'accueil, défaut toujours ouvert, défaut sans DEBUG, défaut sans démonstration, lien toujours affiché, contexte constant, garde limitée à la lecture, variable ignorée). Les tests d'inscription existants déclarent désormais explicitement `PUBLIC_SIGNUP=True` au lieu de dépendre du défaut de l'environnement.

**Conséquence à connaître avant la mise en service réelle :** avec l'inscription fermée, le premier gérant d'une installation doit être créé autrement (décision n° 2, incrément suivant).


## Incrément : commande de création du premier gérant (2026-11-25)

**Décision n° 2 appliquée.** L'inscription publique étant fermée par défaut en production, la première agence se crée par `python manage.py creer_gerant` (procédure : `docs/ops/PREMIER_GERANT.md`). La commande crée le compte avec un mot de passe inutilisable et son agence, et affiche **un lien d'activation à usage unique** (valable 3 jours, jeton Django de réinitialisation) : la personne choisit elle-même son mot de passe. **Aucune option ne permet d'en fournir un.**

**Écart avec ma proposition initiale :** je proposais « un mot de passe saisi ou un lien d'invitation » ; seul le lien est retenu, parce qu'un mot de passe saisi passerait par la ligne de commande ou l'historique du terminal.

**Audit :** nouvelle action `gerant_cree` (migration `audit/0008_gerant_cree`, simple changement de choix) ; l'événement ne contient ni l'adresse ni le lien.

**Preuves :** 14 tests (création, agence et nom, mot de passe inutilisable, aucune option de mot de passe, parcours complet lien → choix du mot de passe → connexion, lien à usage unique, mot de passe faible refusé, https obligatoire, adresse en doublon sans tenir compte de la casse, adresse invalide ou trop longue, événement sans adresse ni lien, consignes affichées) ; 13 sabotages détectés. **Un sabotage n'avait pas prouvé ce qu'il croyait** (la fuite du lien dans l'audit était « détectée » par un plantage de ma propre mutation, qui utilisait une variable avant sa définition) ; rejoué avec une vraie fuite, il est détecté par l'assertion. CI (876 tests) ; suite complète sur PostgreSQL 16 jetable.

**Non couvert :** l'envoi du lien par e-mail (volontairement : le lien est transmis par l'opérateur) ; la création d'un second gérant (par invitation).


## Point F examiné : documents (GED), constats et décisions à prendre (2026-11-25)

**Examen en lecture seule, aucun changement de code.** Ce que le code montre :

| # | Constat | Gravité | Vérifié |
|---|---|---|---|
| F1 | La reprise de la migration `md_GED/0002` ne donne un propriétaire qu'aux documents **ayant un classeur**. Un document sans classeur au moment de la migration garde `user = NULL`. Or toutes les listes filtrent sur `user__in=<agence>` : ce document n'est plus visible ni accessible par personne (pas de fuite, mais une perte d'accès). Les documents créés depuis par l'application reçoivent bien leur propriétaire. | Données existantes seulement ; aucune base réelle mesurée (la base du dépôt est vide) | Lu dans le code (migration et vues) ; non reproduit sur des données |
| F2 | Le **nom d'un document est unique pour toute la plateforme** (`name unique=True`), alors que le reste du projet a été rendu unique par agence. Conséquences : deux agences ne peuvent pas avoir chacune « Contrat.pdf », et le message « Un document avec ce nom existe déjà » **révèle l'existence d'un document d'une autre agence** (divulgation d'information entre agences). | Moyenne (isolation) | Lu dans `md_GED/models.py` ; non reproduit par un test |
| F3 | Vingt clés étrangères utilisent `on_delete=DO_NOTHING` dans les modèles (dont celles des documents vers bien, copropriété, propriétaire, contact, bail). Django ne fait alors rien : la base décide, et sur PostgreSQL la suppression d'un objet encore référencé serait refusée par une erreur de base, donc probablement une erreur 500. | À confirmer | **Non vérifié** : je n'ai pas reproduit la suppression ; à tester avant toute conclusion |

**Pourquoi je ne corrige pas F1 maintenant :** la reprise raisonnable (déduire le propriétaire d'un bien, d'un propriétaire, d'un bail… liés au document) est une inférence métier : un document lié à deux objets d'agences différentes serait ambigu. Elle demande ta décision. **Proposition :** migration qui déduit le propriétaire seulement si tous les objets liés concordent, laisse les autres inchangés et les signale par identifiant (comme la reprise des téléphones).

**Proposition pour F2 :** unicité du nom par agence (migration : contrainte `(user, name)` à la place de l'unicité globale, plus contrôle dans le formulaire), sans divulguer l'existence d'un document d'une autre agence.

**Proposition pour F3 :** commencer par un test qui supprime un parent référencé, pour savoir s'il y a réellement une erreur 500, puis choisir `PROTECT`/`RESTRICT` comme pour la comptabilité.

Ces trois points forment un incrément B3 qui n'a pas été commencé.


## Incrément B3 : documents (GED) et suppressions refusées au lieu de laisser des références orphelines (2026-11-25)

Les trois constats F1, F2 et F3 (voir plus haut) sont traités. **F3 est maintenant vérifié** : avant correction, supprimer l'objet référencé par une clé `DO_NOTHING` réussissait sans erreur, laissait une référence orpheline, et la base le refusait seulement à la validation de la transaction (« The row … has an invalid foreign key »), donc par une erreur 500.

| # | Traitement | Migration |
|---|---|---|
| F1 | Un document sans propriétaire reçoit celui de son classeur, de son propriétaire lié ou de son bail lié, **si tous concordent**. Sinon (aucun lien, ou comptes différents), il est laissé tel quel et signalé par identifiant dans l'avertissement de migration (jamais un nom de document). | `md_GED/0004_documents_sans_proprietaire` (données seulement) |
| F2 | Nom de document unique **par compte** en base (contrainte `user, name`) et **par agence** dans le formulaire ; le nom d'une autre agence ne gêne plus et n'est plus révélé. Message : « Un document de ce nom existe déjà dans votre agence. » | `md_GED/0005_restriction_et_nom_par_compte` |
| F3 | Les 20 clés `DO_NOTHING` (7 des documents, 13 de `md_travaux`) et la clé « immeuble » des documents (qui valait `CASCADE` : supprimer un immeuble supprimait ses documents en silence) passent en `RESTRICT`. La suppression d'un objet encore référencé est refusée immédiatement. La page de suppression d'un classeur gère le cas d'un document apparu depuis son contrôle (refus expliqué, journalisé). Le site d'administration refuse proprement au lieu de planter. | `md_GED/0005…` et `md_travaux/0004_restriction_des_suppressions` |

**Conséquence à connaître :** `RESTRICT` laisse supprimer un compte entier (tout part dans la même cascade), sauf si un document **sans propriétaire** référence l'un de ses propriétaires ou baux : ce document n'est pas emporté par la cascade et la suppression est refusée, avec la liste des documents en cause. C'est voulu (le document signalé par la migration doit être rattaché ou supprimé), mais c'est un refus de plus pour l'administrateur.

**Hypothèses de F1 :** un propriétaire ou un bail donné désigne le compte du document ; deux comptes différents de la **même** agence sont traités comme un conflit (prudence), le document reste à rattacher. Aucune base réelle n'a été mesurée.

**Défaut de modèle remarqué, non corrigé :** le champ du modèle `FICHE_TYPE_INCIDENT` qui désigne le sinistre s'écrit `sinsitre` (faute de frappe) et un sinistre exige un type d'incident qui exige un sinistre (dépendance circulaire). Le module travaux est hors périmètre de ce lot ; à traiter avec lui.


## Bilan de la série B1 à B3 et reste à faire (2026-11-25)

**Fait et vérifié** (chaque ligne : tests écrits d'abord, sabotages, CI ; PostgreSQL 16 jetable pour tout ce qui touche la base) :

| Lot | Contenu |
|---|---|
| B1 | Sécurité et robustesse des anciennes applications sans changement de schéma (limitation des essais, déconnexion en POST, inscription robuste, logo, désinscription, mandats, messages). Correctifs ultérieurs : inscription face à une valeur trop longue, écriture du logo impossible, panne du cache. |
| B2-A | Suppression comptable refusée si quelque chose en dépend (`RESTRICT`). |
| B2-C | Montant d'une opération diverse : débit ou crédit, positif, 2 décimales. |
| B2-B | Montants des prêts décimaux et bornés. |
| B2-E | SIRET en texte de 14 chiffres. |
| B2-D | Téléphones de l'extranet en texte international. |
| Inscription | Réglage `DJANGO_PUBLIC_SIGNUP`, fermée par défaut en production. |
| Premier gérant | Commande `creer_gerant` (procédure : `docs/ops/PREMIER_GERANT.md`). |
| B3 | Documents : nom unique par agence, propriétaire repris, 21 clés en `RESTRICT`. |
| Outillage | Les fichiers créés par les tests vont dans un dossier temporaire. |

**Reste à faire, techniquement (non commencé) :**

1. **42 clés `CASCADE` entre objets métier subsistent** (hors comptes et agences). Celles qu'un écran peut déclencher : la suppression d'un **dossier de travaux** emporte ses interventions, ordres de service, photos, propositions et demandes d'avis ; celle d'un **mandat ou projet** emporte ses « autres informations » ; celle d'un **prêt** emporte ses échéances (voulu) ; celle d'une **fiche extranet** emporte ses liens avec propriétaires, locataires et contacts. La question à trancher est de savoir si chacune de ces cascades est voulue ; la confirmation devrait au moins lister ce qui sera supprimé, comme pour le bail.
2. ~~Module travaux : `sinsitre` et dépendance circulaire~~ **corrigé en B5** (voir la section B5 ci-dessous).
3. **Reprise des téléphones :** l'hypothèse « 9 chiffres = numéro français » convertirait à tort un numéro étranger de 9 chiffres (décision n° 4 du responsable).
4. **Documents orphelins :** ceux que la migration n'a pas pu rattacher (aucun lien, ou comptes différents) restent invisibles et bloquent la suppression du compte qui possède l'un de leurs objets liés ; ils doivent être rattachés à la main.

**Reste à faire, par le responsable (rien de tout cela ne se fait par le code) :**

- **SEC-04 : rotation des secrets** (clé Django, mot de passe de messagerie, base SQLite de l'historique Git), procédure dans `docs/ops/ROTATION_SECRETS.md`. Tant qu'elle n'est pas faite : aucun partage du code ni démonstration à l'extérieur.
- Clarification des droits sur le code, et choix de l'hébergement (D4), avant tout partage.
- Entretiens de terrain (REQ-DEC-02 : non levée). Phases 5 (MOD-00) et 7 (automatisation et IA) toujours suspendues.


## B4 : les cascades voulues sont annoncées avant la confirmation (2026-11-25)

**Décision du responsable** : toutes les cascades restantes sont voulues (dossier de travaux, prêt, fiche extranet, mandat ou
projet de mandat) et l'hypothèse « 9 chiffres = numéro français » de la reprise des téléphones est acceptée. Elle remplace les
points 1 et 3 de la liste « reste à faire » ci-dessus.

**Fait** : la page de confirmation de ces quatre suppressions affiche une ligne « Sera aussi supprimé » qui compte, par type,
tout ce qui disparaîtra avec l'élément (par exemple « 3 fiche photos, 2 fiche interventions »). Le comptage vient du ramasseur
de Django, celui de l'administration : il suit les mêmes clés que la suppression réelle, sans liste écrite à la main. Rien ne
change dans la suppression elle-même ; la ligne n'apparaît pas quand rien d'autre n'est supprimé.

**Mise en œuvre** : `accounts/utility/cascade.py` (`elements_supprimes_avec`, `texte_cascade`), un réglage
`annonce_cascade` dans `ConfirmDeleteMixin` (activé pour le dossier de travaux, le prêt et la fiche extranet) et la même ligne
dans la confirmation des mandats et projets. Tests : `tests/test_cascade_listing.py` (11).

**Limites connues** :
- Les noms de types viennent des noms de modèles (« fiche photos ») : lisibles mais pas élégants ; des noms français dans les
  modèles les amélioreraient, sans migration de données.
- La vue `DeleteDemandeDevis` du module travaux n'est reliée à aucune route (la route `supprimer_demande_devis` utilise
  `DeleteDossierTravaux`) : code mort à supprimer avec le module.
- **Propriétaire, bien, immeuble, copropriété** : aucun écran de l'application ne les supprime (vérifié : tous les appels à
  `.delete()` des vues). Propriétaire et bien ne se suppriment que par l'administration Django, dont la confirmation liste déjà
  les cascades avec le même ramasseur ; immeuble et copropriété ne sont pas dans l'administration. Rien à annoncer ailleurs
  aujourd'hui ; si un écran de suppression est créé pour l'un d'eux, il suffira d'y mettre `annonce_cascade = True`.

**Documents de pilotage ajoutés** (pour les actions du responsable, aucune n'est faite par le code) :
`docs/ops/TABLEAU_DROITS_CODE.md` (droits sur le code, STRAT-DEC-07, à remplir par le responsable) et
`docs/entretiens/GRILLE_NOTES_ET_SYNTHESE.md` (recrutement, fiche de notes, synthèse, hypothèses H15 à H19 en complément de la
trame). Aucune porte n'est déclarée franchie par ces documents.


## B5 : module travaux assaini et documents orphelins rattachables (2026-11-25)

**Module travaux (migration `md_travaux.0005`).**
- `sinsitre` devient `sinistre` (photo de sinistre, carnet de bord, type d'incident) et `desigantion` devient `designation`
  (5 modèles : type d'équipement, photo de sinistre, carnet de bord, sinistre, photo). Renommages sans perte de données
  (test de migration : valeurs et liens conservés).
- Dépendance circulaire rompue : le **type d'incident** est un référentiel, sa clé vers un sinistre est facultative et vidée si
  le sinistre disparaît ; un sinistre se crée désormais en un seul enregistrement.
- Suppressions : un type d'incident **utilisé** par un sinistre ne peut plus être supprimé (`RESTRICT`) ; avant, supprimer un
  sinistre supprimait son type d'incident, donc **tous les autres sinistres de ce type**. Les photos et carnets d'un sinistre
  suivent toujours sa suppression.
- `str()` d'un type d'incident lisait un champ inexistant (`desigantion`) : corrigé par le renommage.
- Tests : `tests/test_travaux_sinistre.py` (10) ; l'assistant de contournement de `tests/test_documents_b3.py` est supprimé.

**Documents orphelins.** Commande `rattacher_documents` (`--lister`, puis `--document N --utilisateur ADRESSE`), procédure dans
`docs/ops/DOCUMENTS_ORPHELINS.md`. Elle ne devine jamais : listing par numéros seulement, refus si un lien (classeur, propriétaire,
bail, copropriété) est d'une autre agence, jamais d'écrasement, trace d'audit `document_rattache` (migration `audit.0009`).
Tests : `tests/test_rattacher_documents.py` (14). **Limite** : bien, contact, immeuble et autre utilisateur n'ont pas de compte
en base, donc l'agence de ces liens ne peut pas être contrôlée (signalé « non vérifiable » dans le listing).

**Reste, après B5 :** les documents orphelins eux-mêmes, qui ne peuvent être rattachés que par une personne qui connaît les
agences (aucune donnée réelle ici) ; le reste des actions du responsable (rotation des secrets, droits, hébergement, entretiens).

**Propositions pour les modules sans écran et les phases suspendues** : `docs/PROPOSITIONS_MODULES_ET_PHASES_SUSPENDUES.md`
(états des lieux, syndic, transaction, Phase 5, Phase 7). Texte de proposition avec des cases `À REMPLIR` ; aucun code, aucune
décision, aucune règle légale, aucun GO. Les modules restants et les Phases 5 et 7 restent suspendus.

**Plan de clôture** : `docs/PLAN_DE_CLOTURE.md` (chaîne critique en 8 étapes, découpage proposé de la Phase 5 en P5.1 à P5.5,
critères de sortie, tâches de la semaine). Préparation uniquement : aucun GO, aucune porte franchie, Phases 5 et 7 toujours
suspendues.

**Outillage des entretiens (2026-11-26)** : parcours de démonstration vérifié (`docs/entretiens/PARCOURS_DEMO_30_MIN.md`, test de
bout en bout), suivi vide (`suivi_entretiens.csv`) et calculateur de synthèse (`scripts/synthese_entretiens.py`) qui applique la
règle de la trame sans décider à la place du responsable. Date du premier entretien : reportée par le responsable. Aucun GO,
aucune porte franchie.


## Phase 5, incrément P5.1 : échéances de conformité saisies à la main (2026-11-26, GO du responsable)

**Décision** : « GO Phase 5 » (`docs/DECISION_LOG.md`, 2026-11-26). Périmètre construit : P5.1 seulement. P5.2 (pièces) et P5.3
(alertes d'accueil) ne sont pas commencés ; P5.4 et P5.5 (matrice réglementaire, moteur, dossier de preuve) restent **hors
périmètre** tant qu'aucune matrice validée par un juriste n'existe. Aucune porte n'est déclarée franchie.

**Fait** (nouvelle application `md_conformite`, migrations `md_conformite.0001` et `audit.0010`) :
- une échéance = intitulé (200 caractères), date, notes (2000 caractères), statut « à faire » ou « fait » avec la date de
  réalisation ; saisie, modification, « marquer comme faite », « rouvrir », suppression (gérant seul, confirmation sans écriture) ;
- par agence (étanchéité vérifiée), par rôle (lecture seule : consulter sans rien écrire), audit de chaque opération (sans
  intitulé ni notes dans la piste) ;
- **fail-closed** : l'outil n'affiche jamais « conforme » ; « Fait » veut dire qu'une échéance saisie a été marquée faite, et la page
  le dit ; **aucune règle légale** dans le code ;
- la base refuse un état incohérent (fait sans date, ou à faire avec une date de réalisation) ; les dates absurdes sont refusées
  (échéance à plus de dix ans, réalisation dans le futur) ; le changement de statut relit l'échéance sous verrou.

**Hypothèses déclarées** (aucun entretien) : un suivi manuel suffit comme premier pas ; pas de lien avec un bail ou un bien (P5.2) ;
statut binaire. À valider avec H21 (`docs/entretiens/GRILLE_NOTES_ET_SYNTHESE.md`).

**Preuves** : `tests/test_conformite.py` (29 tests, écrits d'abord), 15 sabotages détectés (dont deux rejoués : un défaut qui
plantait au lieu de mal fonctionner, et une contrainte dont je ne connaissais pas la forme dans la migration), CI et PostgreSQL 16.
**Non testé par les tests** : le verrou `select_for_update` (SQLite l'ignore ; couvert seulement par la lecture du code).


## Phase 5, incrément P5.2 : pièces jointes aux échéances, par la GED privée (2026-11-26, GO du responsable)

**Fait** (migration `md_GED.0006`, aucune nouvelle application) :
- une pièce est un **document de la GED existante** rattaché à une échéance par une clé facultative `FICHE_DOCUMENT.echeance_conformite`
  : même stockage privé hors du site, mêmes types et taille de fichier, même téléchargement tracé, même nom unique par agence ;
- une page de détail de l'échéance (clic sur l'intitulé) liste ses pièces, permet d'en déposer, de les télécharger et de les
  supprimer (par les écrans de la GED : suppression réservée au gérant) ; la liste des échéances affiche le nombre de pièces ;
- la clé est en **`RESTRICT`** : une échéance qui a des pièces ne se supprime pas (la confirmation l'annonce, le refus est expliqué,
  une pièce ajoutée en même temps est refusée proprement) ; supprimer tout un compte reste possible ;
- le dépôt est audité (`piece_ajoutee`, sans le nom de la pièce) ; une panne d'écriture du fichier est expliquée **sans révéler le
  chemin du serveur** ; une autre agence reçoit 404 pour lire, déposer ou télécharger ; l'échéance et le propriétaire postés sont
  ignorés ;
- la page dit que l'outil **ne tire aucune conclusion de conformité** de la présence ou de l'absence d'une pièce.

**Hypothèses déclarées** (aucun entretien) : une pièce par dépôt, sans type de pièce ni date de validité ; pas de pièce partagée entre
deux échéances (à déposer deux fois) ; mêmes types de fichier que la GED. À valider avec H21.

**Preuves** : `tests/test_conformite_pieces.py` (21 tests, écrits d'abord) ; 15 sabotages détectés dont trois rejoués : un défaut
masqué par le garde-fou de la base (le test vérifie maintenant le message), un défaut qui plantait (rejoué avec un vrai défaut :
échéance lue dans la requête), et une dérive de migration que seul le contrôle des migrations de la CI voit (`on_delete` n'agit pas dans
la base). CI et PostgreSQL 16.

**Constat d'hygiène, non traité** : plusieurs modules de test créent un dossier temporaire à l'import sans jamais le supprimer
(506 dossiers, 72 Mo laissés dans `/tmp` par mes exécutions) ; à corriger dans un petit incrément d'outillage.


## Phase 5, incrément P5.3 : alertes d'accueil des échéances de conformité (2026-11-26, GO du responsable)

**Fait** (`annonces/home.py`, aucune migration) : l'accueil signale, parmi les échéances de conformité **saisies et encore à faire** de
l'agence, celles **en retard** (alerte urgente, avec l'âge de la plus ancienne) et celles **à faire d'ici 30 jours** (à préparer, avec
la date de la prochaine), avec un lien vers la liste. Mêmes règles que les loyers et les prêts : une échéance due aujourd'hui n'est pas
en retard, l'horizon est inclus, les échéances **faites** ne déclenchent rien, une agence ne voit que les siennes, les échéances ouvertes
comptent dans les éléments suivis (état « rien à signaler ») et une agence qui n'a que des échéances faites n'est plus « vide ».

**Fail-closed** : aucun texte de l'accueil ne dit « conforme » (test sur le texte et sur la page) ; l'état calme dit seulement
« Rien à signaler aujourd'hui », jamais qu'une obligation est remplie.

**Hypothèses déclarées** (aucun entretien) : seules les échéances « à faire » comptent ; « proche » = 30 jours comme les loyers ;
pas de niveaux d'alerte. À valider avec H21.

**Preuves** : `tests/test_home_conformite.py` (15 tests, écrits d'abord, 12 rouges avant), 10 sabotages détectés dont un rejoué (motif
ambigu, appliqué deux fois). Les tests existants de l'accueil (`tests/test_home.py`) passent inchangés.

**Phase 5 : état.** P5.1, P5.2 et P5.3 faits. **P5.4 (matrice réglementaire versionnée et moteur fail-closed) et P5.5 (dossier de preuve)
restent bloqués** : il n'existe aucune matrice validée par un juriste (REQ-DEC-05 et 20) et je n'écris aucune règle légale de mémoire. La
Phase 5 n'est donc **pas terminée** ; aucune porte n'est déclarée franchie.

**Hygiène traitée dans la foulée** : les dossiers temporaires créés à l'import par onze modules de test ne s'accumulent plus
(lanceur : `src/test_runner.py`, `tests/test_media_isolation.py`) ; une exécution complète n'en laisse aucun.


## Phase 5, incrément P5.4 (structure seulement) : matrice réglementaire versionnée et moteur fail-closed (2026-11-26)

**Décision du responsable** : « prépare la structure de la matrice (colonnes, versionnement, fail-closed) avec un jeu de test fictif
clairement marqué, sans aucune règle légale réelle ». Périmètre construit : la **structure**. La **matrice reste vide** et P5.4 n'est pas
terminé : le contenu attend un juriste (REQ-DEC-05 et 20). Détail : `docs/MATRICE_REGLEMENTAIRE_STRUCTURE.md`.

**Fait** (migration `md_conformite.0002`, application `md_conformite`) :
- modèle `RegleConformite` : code, version, profil, intitulé, périodicité en mois, source, date de consultation, référence et date de
  validation, période de vigueur, statut (brouillon, validée, retirée) ; la base refuse une règle **validée** incomplète (source, référence,
  dates, périodicité), une validation antérieure à la consultation, une période inversée, une règle fictive sans la marque `[FICTIF]` et
  deux fois la même version ;
- **versionnement** : une règle validée ne se modifie pas (nouvelle version) et ne se supprime pas ; une règle retirée est définitive ;
  l'administration le rend lisible (champs figés, erreur de formulaire au lieu d'une erreur 500) ;
- **moteur fail-closed** (`md_conformite/moteur.py`) : calcule la prochaine échéance seulement avec une règle validée, complète, sourcée, en
  vigueur et sans ambiguïté ; sinon « indéterminé » avec les motifs ; **aucun état « conforme »** ; fins de mois ramenées au dernier jour ;
- **jeu fictif tenu à l'écart** : marque imposée par la base, refus par le moteur hors des tests, réglage constant à `False` non lu dans
  l'environnement, aucune donnée dans les migrations, base neuve vide (tests).

**Non fait** : relier une échéance à une règle, afficher le résultat du moteur dans l'application, dossier de preuve en PDF (P5.5), toute
règle réelle. **Limites connues** : une écriture directe en base contourne le formulaire pour les champs non contraints ; les modifications de
la matrice sont maintenant dans la piste d'audit (voir plus bas).

**Preuves** : `tests/test_matrice_conformite.py` (47 tests, écrits d'abord) ; 25 sabotages détectés (base, modèle, moteur, administration,
réglage). Trois découvertes utiles : une contrainte `CHECK` laissait passer une périodicité vide (`NULL >= 1` vaut « inconnu » en SQL) ;
l'administration décidait des champs figés d'après le statut en mémoire (une tentative de saisie refusée) au lieu du statut enregistré ; et mon
premier jeu de sabotages était faussé par un test déjà en échec à l'état sain : refait avec l'état sain vérifié d'abord.

**Revue de P5.4 (relecture demandée, défaut trouvé et corrigé)** : `save()` et `delete()` de `RegleConformite` lisaient le statut puis
écrivaient sans transaction ni verrou ; une validation faite entre les deux pouvait être écrasée (sauvegarde depuis un brouillon obsolète)
ou un brouillon tout juste validé supprimé, ce qui contredisait « une règle validée ne se modifie pas ». Contrôle et écriture se font maintenant
dans une transaction sous `SELECT ... FOR UPDATE`. Prouvé sur PostgreSQL 16 : le test qui vérifie que le verrou part (ignoré sur SQLite) passe,
et il échoue quand on retire le verrou de `save()` ou de `delete()`. Secrets et nommage relus : rien à signaler.

**P5.4, piste d'audit de la matrice (2026-11-26, demande du responsable)** : chaque création, modification d'un brouillon, validation et retrait
d'une règle est inscrit dans la piste (`audit.0011`, action `regle_conformite` : code, version, statut, opération, auteur de la requête), depuis le
modèle donc par tous les chemins (administration comme code) ; sans changement, rien n'est inscrit ; un changement refusé ne laisse aucune trace ;
la piste ne contient jamais la source ni la référence de validation ; l'écriture se fait après la transaction, donc une panne de la piste ne
bloque pas le changement. Une suppression de brouillon est déjà journalisée par le journal des suppressions. `tests/test_matrice_audit.py`
(11 tests, 9 rouges avant), 11 sabotages détectés, dérive de migration vue par le contrôle des migrations de la CI. **Limite levée** : « les
modifications de la matrice par l'administration ne sont pas dans la piste d'audit » ; il reste qu'une écriture directe en base la contourne.

**P5.4, lien entre une échéance et une règle de la matrice (2026-11-26, demande du responsable)** (`md_conformite.0003`) : sur la page d'une
échéance **à faire**, on choisit une règle proposée (validée, jamais fictive hors des tests) et la date de la dernière réalisation ; l'application
interroge le **moteur fail-closed** : si la règle est validée, complète, sourcée, en vigueur et sans ambiguïté, l'échéance prend la date calculée
et garde la **version précise** de la règle et la date de départ (pour être expliquée, avec la source affichée) ; sinon **rien ne change** et le
motif est expliqué. Une échéance reliée ne permet plus de modifier sa date à la main (détacher la règle d'abord ; le titre et les notes restent
modifiables). Lier et détacher sont audités (code et version de la règle, jamais sa source). La base impose « règle et date de départ ensemble » ;
une règle utilisée ne peut pas être supprimée. **La matrice livrée est vide** : la page le dit et ne propose rien.
**Aucune règle légale** : tout le test utilise des règles fictives marquées. **Preuves** : `tests/test_conformite_regle.py` (25 tests, écrits d'abord),
19 sabotages détectés dont trois rejoués : un test qui ne vérifiait que l'audit alors que la vue plantait, une date future que le moteur refusait de
toute façon (le test regarde maintenant le message de chaque ligne de défense), et un sabotage mal conçu qui n'enlevait rien. Défaut trouvé à la
relecture : une date calculée de plus de dix ans rendait l'échéance **non modifiable, même son titre** (la date désactivée était jugée comme une
saisie) ; corrigé. **Pas encore fait** : créer l'échéance suivante après « faite » à partir de la date de réalisation, et le dossier de preuve (P5.5).

**Revue du lien échéance ↔ règle (relecture demandée par le contrôle de fin de session, défaut trouvé et corrigé)** : si la règle qui a servi à
calculer une échéance est ensuite **retirée** ou si sa période de validité est terminée, la page de l'échéance continuait de la présenter comme sa
base, sans avertissement : contraire au principe fail-closed. La page affiche maintenant « Cette échéance n'est plus couverte par une règle en
vigueur » (dernier jour de validité inclus) et propose de détacher puis recalculer ; elle ne dit jamais « conforme ». Preuves exécutées : migration
0003 défaite puis refaite sur **PostgreSQL 16** avec une ligne existante (1 ligne, 2 colonnes, 1 contrainte avant ; 1, 0, 0 en arrière ; 1, 2, 1 après) ;
clés d'audit du lien vérifiées contre le contrôle des fragments interdits (test) ; variable de gabarit `a_faire` renommée `est_a_faire`.
`tests/test_conformite_regle.py` : 30 tests, 8 sabotages supplémentaires détectés.


## P5.4 (suite) : l'échéance suivante est créée automatiquement après « faite » (2026-11-26, demande du responsable)

**Fait** (migration `md_conformite.0004`, code dans `md_conformite/suite.py`, produit par un agent en copie de travail isolée puis **relu et revérifié**
par moi après fusion). Quand une échéance reliée à une règle de la matrice est marquée « faite », le moteur fail-closed calcule la prochaine date à
partir de la date de réalisation. S'il répond, une nouvelle échéance est créée (compte de la personne qui agit, même intitulé, notes vides, à faire,
règle en vigueur avec sa version exacte, point de départ = date de réalisation) et journalisée (`suivante_creee` : code et version de la règle, jamais
le texte de la source). S'il ne peut pas répondre (règle hors vigueur, ambiguë, fictive hors tests…), rien n'est créé et les motifs sont affichés. Sans
règle, rien n'est créé : aucune récurrence n'est connue. **Idempotence** : clé `precedente` et contrainte d'unicité (au plus une suivante par échéance) ;
rouvrir puis refaire ne crée pas de doublon, une suivante supprimée peut être recréée. Création sous verrou, dans la même transaction que le passage à
« fait » ; l'audit et les messages sont écrits **après** la transaction, donc une panne de la piste ne défait jamais un « fait » ; un conflit d'unicité
donne un message, jamais une erreur 500. La matrice livrée reste vide ; aucun texte ne dit « conforme ».

**Vérifié après fusion** : CI 1175 tests, suite complète PostgreSQL 16 1175 tests (l'agent annonçait 1157 sur sa base, avant mes ajouts). L'agent
rapporte 26 tests, 13 sabotages détectés et la migration défaite puis refaite sur PostgreSQL avec une ligne existante.
**Limites connues** : la concurrence réelle est prouvée sur PostgreSQL seulement (`tests/test_conformite_concurrence.py`, 2026-11-26) : le verrou de ligne et le contrôle « déjà faite »
sont protégés ; la contrainte d'unicité et le point de sauvegarde sont des protections en profondeur que le verrou rend inatteignables (prouvées par les tests séquentiels) ; tout `IntegrityError` à cet endroit donne le même message (course ou autre contrainte), avec `logger.exception` pour le diagnostic ; la page de détail
relie désormais l'échéance précédente et la suivante (limitées à l'agence) ; supprimer une échéance est tracé dans l'audit (identifiants seulement) et, si elle a une suivante,
l'écran le dit ; la suivante reste détachée (`precedente` passe à NULL), donc
rouvrir puis refaire une échéance dont la suivante a été détachée peut en créer une autre ; une réalisation très ancienne peut créer une suivante déjà en retard
(voulu : l'écart apparaît à l'accueil) ; le libellé des messages n'a pas été relu par une personne.

## Mesure des gestionnaires d'erreur (`except`) par exécution (2026-11-26)

Un traceur de lignes lancé pendant la suite complète, comparé aux blocs `except` trouvés par analyse syntaxique, a remplacé un inventaire par `grep`.
Première mesure (processus des tests seul) : **78 blocs sur 106** parcourus. Pour les scripts lancés en sous-processus (sauvegarde, restauration, santé…), le
traceur est installé dans une **copie jetable** de l'environnement Python, qui écrit un relevé à la fin de chaque processus (jamais dans le dépôt).
Après ajout de tests avec pannes injectées : **104 blocs sur 106** parcourus, tous processus confondus (100 processus ont écrit un relevé). Les deux restants
sont dans les classes `UpdateDemandeDevis` et `DeleteDemandeDevis` de `md_travaux`, que **aucune des 139 routes** ne résout (vérifié par exécution) : code mort.
**Défaut réel trouvé par cette mesure** : les trois pages d'inscription n'affichaient que les erreurs par champ ; quand la base refusait un compte, le correctif de
la série B1 évitait l'erreur 500 mais son message global n'était jamais affiché (encadré rouge vide). Corrigé dans les trois gabarits.
Tests : `tests/test_error_handlers.py` (13 gestionnaires de l'application), tests des scripts et des réglages dans `tests/test_backup_restore.py`,
`tests/test_production_settings.py`, `tests/test_synthese_entretiens.py`. **Limite** : la mesure prouve qu'un bloc est parcouru, pas que son contenu est juste ;
les tests vérifient l'effet de chaque panne et les sabotages montrent qu'ils peuvent échouer.


## Phase 5, incrément P5.5 : dossier de preuve PDF d'une échéance (2026-11-26, demande du responsable)

**Fait** (aucune migration ; `md_conformite/dossier_preuve.py`, `views_preuve.py`, `tests/test_dossier_preuve.py` ; produit par un agent en copie de travail isolée,
puis **relu, fusionné et revérifié** par moi). Page de détail de l'échéance : lien « Dossier de preuve (PDF) », route GET `dossier_preuve_echeance`, ouverte à tout membre
de l'agence (lecture seule comprise : c'est une lecture) ; autre agence : 404. Le PDF **rassemble** : en-tête (agence, date d'édition), échéance (intitulé, date, statut, date de
réalisation, notes bornées), règle de la matrice appliquée (code, version, profil, périodicité, source intégrale, dates de consultation et de validation, référence de validation,
point de départ, alerte si retirée ou hors vigueur ; sinon « Aucune règle de la matrice appliquée : échéance saisie à la main »), pièces (nom, type de fichier, taille et empreinte
SHA-256 calculées à l'édition depuis le stockage privé, lues par blocs ; un fichier introuvable ou illisible est dit sans chemin serveur et le dossier est quand même produit),
historique d'audit de l'échéance (date, opération, numéro de compte, jamais l'e-mail ni le texte de source). Il **ne certifie jamais** que l'obligation est remplie : mention en tête,
en pied et au bas de chaque page. Réponse `application/pdf` en pièce jointe, en-têtes anti-cache, événement d'audit `telechargement_document` écrit seulement APRÈS production du PDF ;
un échec du rendu est journalisé et donne la page 500 sans détail, sans événement d'audit. Bornes : source 200 000 caractères, notes 1 500, 200 pièces, 200 événements, 6 000 lignes,
64 Mio par fichier haché. Le texte est dessiné ligne à ligne (comme les quittances) : aucune balise n'est interprétée.

**Vérifié par moi après fusion** : CI 1230 tests ; suite complète PostgreSQL 16 : 1230 tests ; mesure des blocs `except` à travers tous les processus : 109/111 (les 5 gestionnaires du
code P5.5 sont parcourus, les 2 restants sont les classes `*DemandeDevis` inatteignables, dont les gestionnaires ont été exécutés directement) ; ruff aux règles exactes de la CI : propre ; scan de
secrets sur les 961 lignes ajoutées : rien (une chaîne longue est le vecteur de test public SHA-256 de « abc »). **PDF regardé** : un dossier généré avec des données fictives, converti en image, est
lisible et bien structuré (accents, apostrophes, balise `<b>` affichée telle quelle, empreintes, pagination « Page i / n »). L'agent rapporte 55 tests, 21 sabotages détectés (que je n'ai pas rejoués)
et un défaut trouvé par PostgreSQL (le caractère NUL est refusé dans un champ texte ; le test a été corrigé).

**Limites connues** : le « nom de fichier d'origine » n'est pas disponible (la GED ne conserve que le nom aléatoire et le nom saisi) ; tout caractère que l'encodage cp1252 ne représente pas devient « ? »,
le dossier compte ces caractères et l'indique en tête et en pied (le texte d'origine reste dans l'application) ; les espaces multiples de la source sont réduits (les sauts de ligne sont conservés) ; la génération est synchrone, avec hachage de
jusqu'à 200 pièces, temps mesuré le 2026-11-26 : 200 pièces de 1 Mio en 0,37 s, 50 pièces de 10 Mio (limite de dépôt de la GED) en 0,40 s, mémoire constante (≈ 1 Mo) ; le pire cas réel (200 × 10 Mo) n'est pas mesuré, extrapolé à ≈ 1,5 s à cache chaud et plus sur un disque froid ; les bornes sont des valeurs choisies, pas validées par le métier ; `views_preuve.py` importe deux fonctions privées de `views.py`
(`_echeances_de_l_agence`, `_regle_perimee`). **Défauts de présentation vus sur le PDF réel** : les blocs de pièces sont serrés (le titre d'une pièce colle à l'empreinte de la précédente) et les lignes
d'audit sont verbeuses (« operation=creee », libellé d'action complet) avec un saut de page possible au milieu d'un événement.

**Phase 5 : état.** P5.1, P5.2, P5.3, P5.5, la structure de la matrice, le lien échéance ↔ règle et l'échéance suivante sont faits. **La Phase 5 n'est pas terminée** : le contenu de la matrice reste à
fournir par un juriste (REQ-DEC-05 et 20) et aucun entretien ni pilote n'existe ; aucune règle réelle n'a jamais traversé ce code. Aucune porte n'est déclarée franchie.


## P5.4 (suite) : la matrice V2 importée en BROUILLON, non validée (2026-11-26, demande du responsable)

**Ce qui existe.** `python manage.py charger_matrice_brouillons [--a-blanc] [--fichier …]` charge dans la matrice les règles
périodiques que la proposition V2 **retient** (17 sur les 30 de sa partie A). Les données (`md_conformite/donnees/matrice_v2_brouillons.json`)
sont une extraction mécanique du document, sans texte juridique ajouté. Chaque brouillon porte, dans sa source : la citation V1, le niveau de
vérification (P, O ou S), le point de départ proposé, les réserves V1 et la décision, la correction et les contrôles requis de la V2.

**Garde-fous prouvés (32 tests, 19 sabotages détectés).** Tout est créé au statut brouillon, jamais fictif, sans date de vigueur ni référence
de validation. Une règle déjà présente (validée ou non) n'est jamais touchée. Les données sont validées avant la moindre écriture : une ligne
fautive n'écrit rien. Le moteur renvoie « indéterminé » pour chacun des 17 codes importés. Chaque création laisse une trace d'audit sans la source.

**Les 13 règles écartées** (la V2 les marque à corriger, à suspendre, à confirmer ou à classer) : `hoguet-garant-comptes-annuels`,
`hoguet-garantie-attestation`, `gerance-reddition-comptes`, `copro-registre-maj-annuelle`, `copro-fiche-synthetique`, `copro-pppt-actualisation`,
`copro-dpe-collectif`, `copro-chaudiere-entretien`, `copro-chaudiere-controle-400kw`, `copro-pac-entretien`, `copro-porte-garage-entretien`,
`copro-incendie-verification`, `bail-attestation-assurance`.

**Limites, dites telles quelles.** Rien de ceci n'est une règle applicable : les 17 sont des **propositions** dont plusieurs, selon la V2 elle-même,
n'ont pas la bonne forme de calcul (année civile, délai après un événement, seuils) et ne pourront pas être exprimées par « tous les N mois »
sans un autre incrément. Les textes n'ont été lus dans leur version consolidée ni par la V1 ni par la V2. Les profils (libellés) sont à arrêter avec
le juriste. P5.4 et P5.5 gardent leur condition : **aucune échéance réelle ne doit s'appuyer sur ces brouillons avant validation écrite**.


## Phase 5 : limites connues levées ou mesurées (2026-11-26)

Après la demande « terminer hors Phase 7 » (la Phase 7 reste suspendue, aucun GO ne la nomme). Rien ici ne touche à la matrice, qui attend la validation du juriste avant la mise en production.

| Limite | Résultat | Preuve |
|---|---|---|
| Deux clics simultanés sur « faite » non exercés | **prouvé sur PostgreSQL** : 1 seule suivante pour 2 et 5 clics, jamais deux suivantes en course avec une réouverture ; cas limites sous concurrence (date vide = aujourd'hui, invalide, future, sans règle, échéance inconnue) | `tests/test_conformite_concurrence.py` (12 tests), sabotages : verrou retiré et contrôle « déjà faite » retiré détectés |
| Pas de lien vers l'échéance précédente ou suivante | **fait** (page de détail, limité à l'agence) | `tests/test_conformite_chainage.py` |
| Suivante détachée sans bruit à la suppression | **dit à l'écran et tracé** ; la suppression d'une échéance n'était **pas du tout tracée** dans l'audit : corrigé (identifiants seulement, jamais l'intitulé ni les notes) | idem, 14 sabotages détectés |
| Caractères non latins perdus sans le dire | **comptés et signalés** en tête et en pied du PDF | `tests/test_dossier_preuve_caracteres.py` (17 tests), 12 sabotages détectés |
| Temps de génération avec 200 pièces non mesuré | **mesuré** (voir ci-dessus) ; aucun changement de code nécessaire | script de mesure, hachage par blocs |

**Reste ouvert, honnêtement** : la suivante détachée n'est pas rattachée automatiquement (rouvrir puis refaire peut en créer une autre) ; le pire cas de temps n'est pas mesuré sur disque froid ; le contenu de la matrice, les entretiens de terrain, la rotation des secrets (SEC-04), le tableau des droits et le choix d'hébergement (D4) restent des actions humaines.


## Phase 7, incrément P7.1 : relances de loyer proposées automatiquement, validées par une personne (2026-11-26, GO du responsable)

GO de la Phase 7 donné par le responsable (voir `DECISION_LOG.md`). Périmètre prudent retenu **par défaut** : l'ordre du plan de clôture (relances validées par un humain, puis notifications, puis IA qui suggère) ; **ce premier incrément ne contient aucune IA et n'envoie rien**.

| Ce qui existe | Détail |
|---|---|
| Commande `proposer_relances_loyer [--a-blanc]` | pour chaque loyer en retard et chaque niveau que les règles de la P6.5 autorisent, crée un **brouillon** « proposé automatiquement » ; tout-ou-rien (transaction), plafond de 500 par exécution, relançable sans doublon (contrainte de base + point de sauvegarde) |
| Interrupteur `DJANGO_PROPOSER_RELANCES` | **désactivé par défaut** ; sans lui, la commande refuse d'écrire (seul `--a-blanc` reste permis) ; transmis par le kit de déploiement, à `false` |
| **Validation humaine obligatoire** | route `valider_relance` : une personne (rôle d'écriture) relit et valide ; **qui et quand** sont conservés ; sans validation, la proposition **ne peut ni être marquée envoyée ni être envoyée par e-mail** (contrôle sous verrou, avant l'envoi) ; **modifier le texte annule la validation** (tracé) ; garantie **en base** : une proposition ne peut pas être « envoyée » sans validation enregistrée |
| Affichage | la page des relances étiquette « Proposée automatiquement », dit si elle est « Validée » ou « à relire et valider », et n'offre le bouton qu'aux propositions non validées ; le formulaire de relecture affiche un bandeau |
| Piste d'audit | `proposee` (acteur : aucun, c'est le système), `validee`, `validation_annulee` ; niveau et mode seulement, **aucune donnée personnelle** |

**Preuves.** 49 tests (`tests/test_relances_proposees.py`) en plus des 60 de la P6.5, qui passent toujours ; **30 sabotages détectés** (garde-fous d'envoi retirés, validation écrasée ou non annulée, proposition pré-validée ou non marquée, règles d'éligibilité ou transaction ou plafond retirés, interrupteur par défaut activé, import de la fonction d'envoi, contrainte de base supprimée, étiquettes retirées…), dont celui du point de sauvegarde, détectable **seulement sur PostgreSQL** (vérifié sur un vrai PostgreSQL 16). Quatre sabotages d'abord non détectés ont conduit à renforcer les tests (doublon concurrent réel, analyse des imports, contrainte réellement retirée).

**Ce que ce premier incrément ne fait PAS, dit tel quel :**
- **Aucune IA** : le cadre écrit (fournisseur, lieu de traitement, accord sur les données) n'existe pas, donc rien n'est branché.
- **Aucun planificateur** : personne ne lance la commande ; il faudra un cron, une fois le pilote et le cadre d'usage décidés.
- **Aucun pilote en production** : le plan de clôture le demande pour la Phase 7 ; la Phase 5 n'y est pas non plus.
- Le second rappel n'est proposé qu'**après** qu'une personne a envoyé le premier et que 7 jours ont passé : le système ne peut donc jamais enchaîner deux relances sans geste humain.
- Les textes restent des brouillons **non validés juridiquement** ; une validation « humaine » est un clic de relecture, **pas** une garantie juridique ; tout rôle d'écriture peut valider (pas de double validation) ; un seul interrupteur global (pas de choix par agence) ; pas de notification (l'alerte d'accueil des propositions à valider est faite : voir P7.2 ci-dessous) ; l'envoi par e-mail reste désactivé par défaut (SEC-04).
- Les conditions du `DECISION_LOG` restent **non levées** : matrice validée par un juriste, entretiens, rotation des secrets, hébergement.


### Phase 7, incrément P7.2 : l'accueil signale les propositions à valider (2026-11-26)

L'accueil affiche, dans « à préparer » (ce n'est pas une urgence), une ligne **« N relance(s) proposée(s) automatiquement à valider »** avec la phrase « Rien n'est envoyé tant qu'une personne ne l'a pas relue et validée » et le bouton « Relire et valider » vers la page des relances. Sont comptées : les propositions en brouillon, non validées, dont le loyer est **encore en retard** (échu strictement avant aujourd'hui et non soldé) ; un brouillon manuel, une proposition validée ou un loyer soldé entre-temps n'y sont pas. Cloisonnement par agence ; une seule requête de comptage (le nombre de requêtes ne grandit pas avec le nombre de propositions).

**Preuves.** 22 tests (`tests/test_home_relances_proposees.py`), les 143 tests existants de l'accueil, des loyers et des relances passent toujours ; 12 sabotages détectés (validées ou manuelles comptées, loyer non échu ou soldé compté, agence non cloisonnée, ligne devenue « urgente », pluriel ou lien ou libellé faux, phrase rassurante perdue, une requête par proposition, limite « aujourd'hui »). Un sabotage d'abord non détecté (loyer dont la date a été repoussée) a conduit à trois tests de limites.

**Limites.** Pas de notification par e-mail ni de rappel ; la ligne reste tant qu'une personne n'a pas validé ou supprimé le brouillon ; aucun planificateur ne crée les propositions ; aucune IA.


### Phase 7, incrément P7.3 : commande planifiable sans bruit, et cadre écrit pour l'IA (2026-11-26)

**Option `--si-active`** de `proposer_relances_loyer` : tant que `DJANGO_PROPOSER_RELANCES` n'est pas « true », la commande **sort sans erreur et sans rien écrire** en disant comment l'activer, au lieu d'échouer chaque jour dans un planificateur ; activée, elle fait le travail normalement ; `--a-blanc` est inchangé ; sans l'option, la commande refuse toujours bruyamment. 5 tests de plus (54 au total pour la Phase 7), **6 sabotages détectés**. **Aucun planificateur n'est installé** : un cron de l'hébergeur lancerait `python manage.py proposer_relances_loyer --si-active` ; la syntaxe propre à Scalingo est à vérifier dans sa documentation (non lue ici).

**`docs/ops/CADRE_IA.md`** : modèle de **cadre écrit pour toute IA**, critère de sortie de la Phase 7. Il rappelle les invariants déjà appliqués par le code (une IA suggère, une personne décide ; aucun envoi ni décision automatique ; fonction coupée par défaut ; audit sans donnée personnelle), liste **12 décisions à prendre, toutes laissées « À REMPLIR »**, propose des garde-fous techniques **non construits** (passerelle unique, liste blanche de champs, plafonds, sortie toujours en brouillon, journalisation sans contenu, panne sans conséquence) et interdit de brancher un fournisseur tant que le cadre n'est pas signé. **Aucune IA n'est branchée ; rien n'est affirmé sur le plan juridique.**

**Reste, dit tel quel :** le cadre est à remplir et à signer par toi (et un juriste ou délégué à la protection des données) ; aucun pilote en production ; les notifications par e-mail restent bloquées par SEC-04.


### Sécurité : balayage de toutes les routes à identifiant (2026-11-26)

**Constat avant de commencer.** Le dépôt contenait déjà, pour la mission « renforcement de la sécurité » : refus par défaut des rôles et filtres de compte par vue (S1 à S3 de `SECURITY_AUDIT.md`, traités), suppressions en POST avec CSRF, confirmation, rôle et piste d'audit (D9), limitation des connexions, comptes désactivés refusés, stockage privé des documents, validation de la taille et de l'extension. Aucun test ne parcourait **toutes** les routes depuis un autre compte.

**Ajout : `tests/test_balayage_inter_comptes.py`** (8 tests). Alice possède 2 objets de **chaque** modèle de l'application (marqueurs uniques) ; Bob (autre compte) puis un visiteur anonyme demandent **chacune des routes à identifiant** (255 routes dont l'adresse est analysable, GET puis POST). Violations recherchées : donnée d'Alice visible, fichier servi, **modification de la moindre ligne métier**, e-mail envoyé, erreur 500 (identifiants 0 et 999999). Chaque route est jouée dans un point de sauvegarde annulé : une faille ne fausse pas les suivantes. Un témoin vérifie que le détecteur voit les données quand le propriétaire les demande.

**Résultat : aucune faille trouvée** par ce balayage sur l'état actuel. **7 sabotages détectés** (filtre de compte retiré sur locataires, baux, loyers, téléchargement GED, suppression d'un prêt, suppression d'un dossier de travaux ; connexion et filtre retirés sur le téléchargement pour un visiteur).

**Limites, dites telles quelles.** Seuls les identifiants 1 et 2 (ceux d'Alice) et 0 et 999999 sont essayés ; les routes à expression régulière ou à paramètre autre qu'entier ne sont pas balayées (un paramètre texte reçoit « x ») ; un objet qui n'existe qu'après une étape préalable (par exemple une invitation à jeton) n'est pas couvert ; aucune donnée de lecture non textuelle (contenu d'un fichier) n'est comparée, seul le fait qu'un fichier soit servi compte ; le rôle de Bob est celui d'un nouveau gérant de sa propre agence (pas un rôle restreint de la même agence : cas couvert par `tests/test_roles.py`). Ce test ne remplace pas une relecture humaine ni un test d'intrusion.

**Écarts de la mission restés ouverts** (non traités ici, à décider un par un) : en-têtes de sécurité (CSP, Referrer-Policy, Permissions-Policy) ; durée de vie et inactivité des sessions ; contrôle de la **signature réelle** des fichiers (S14) et analyse antivirus ; authentification à deux facteurs ; politique de conservation des données.


### Données, incrément D1 : débit et crédit des opérations diverses en décimal (2026-11-26)

**Avant :** deux colonnes de texte libre ; seul le formulaire contrôlait (B2-C), la base acceptait « abc », deux montants ou aucun.
**Maintenant :** `DecimalField(12, 2)` pour le débit et le crédit, minimum un centime, et **contrainte en base** `operation_diverse_un_seul_montant_positif` (un montant au débit OU au crédit, jamais les deux, jamais aucun, strictement positif).

- **Une seule règle de lecture** (`md_cptable/controle_montants.py`) partagée par le formulaire, la commande de contrôle et la migration : virgule ou point, espaces de milliers (y compris insécables), 10 chiffres et 2 décimales au plus, zéro refusé. Un message d'erreur n'affiche **jamais** la valeur reçue, seulement le motif.
- **Commande en lecture seule `controler_montants_operations`** : dit combien d'opérations sont lisibles et liste, par motif, les identifiants de celles qui ne le sont pas. Elle ne modifie rien ; elle sort en erreur s'il y a une anomalie. **À lancer sur chaque base réelle avant de migrer.**
- **Migration `md_cptable.0008_montants_decimaux`** : contrôle et normalise d'abord les valeurs existantes, puis **REFUSE de s'appliquer** s'il reste une valeur illisible, deux montants ou aucun montant (rien n'est effacé, rien n'est deviné ; une seule transaction, la base reste telle qu'elle était), puis change le type, puis ajoute la contrainte. **Retour arrière** testé : les colonnes redeviennent du texte, mêmes valeurs à deux décimales (« 150 » devient « 150.00 »), la contrainte disparaît.
- Adaptés : le formulaire (renvoie un décimal), la fabrique de tests (valeur par défaut valide pour ce modèle), les données de démonstration (plus de texte vide).

**Effet sur l'existant :** une base qui contient une opération avec deux montants, aucun montant ou un texte illisible **ne migrera pas** tant que ces opérations n'ont pas été corrigées depuis l'application. C'est voulu (rien n'est perdu), mais cela peut bloquer un déploiement : lancer la commande de contrôle avant. **Non vérifié :** une base réelle de production (aucune n'existe à ce jour).

**Preuves :** 33 tests (rouges avant le code), dont migration sur des données de l'ancien schéma, refus avec identifiants et sans valeur, retour arrière, contrainte vérifiée par la base ; **14 sabotages détectés** (contrainte retirée ou affaiblie, refus supprimé, lignes en anomalie supprimées, normalisation retirée, zéro accepté, trois décimales, espaces insécables, virgule, deux montants ou aucun non détectés, commande qui n'échoue plus, qui affiche les valeurs, qui écrit) ; un 15ᵉ (le formulaire qui renvoie du texte) est **équivalent** (Django reconvertit en décimal à l'enregistrement) et écarté.

**Décisions du responsable le 2026-11-26 :** codes comptables numériques (D3 : rien à migrer) ; propriétaire avec opérations : **archivé** (D5 : incrément à concevoir, non commencé). **Reste ouvert :** D2 (taux et montant d'un ordre de service), D4 (unicités globales), D5 (archivage), D6 à D9.


### Données, incrément D2 : taux, honoraires et montant d'un ordre de service en décimal (2026-11-26)

**Avant :** `taux_interet` (prêt), `taux_ht`, `taux_tva`, `honoraire_ht_rech_locat`, `honoraire_ht_etat_lieu` (mandat) en **texte libre** (« 12%, 1.123%, etc… ») ; `montant_os` (ordre de service) en **entier**, donc sans centimes. Les deux honoraires n'étaient **pas dans ma première mesure** (D2 du rapport) : je les ai trouvés en lisant le code et je les ai ajoutés.
**Maintenant :** taux en décimal de **0 à 100** (3 décimales) ; honoraires et montant d'ordre de service en décimal **positif ou nul** (2 décimales, 10 chiffres) ; **contraintes en base** sur chaque colonne (`pret_taux_entre_0_et_100`, `autre_infos_*`, `ordre_service_montant_positif_ou_nul`).

**Hypothèses métier, à confirmer par toi :** un taux est un **pourcentage** ; un honoraire et un montant d'ordre de service sont des **montants en euros** ; **zéro est permis** (« 0 € hors taxes » figure dans le modèle de mandat imprimé).

- **Une règle de lecture** (`core/lecture_valeurs.py`) partagée par les formulaires, la commande de contrôle et les trois migrations : virgule ou point, espaces (dont insécables), unité finale « % » ou « € / EUR / euros ». Un message ne contient jamais la valeur reçue, seulement le motif (illisible, hors des bornes, négatif, absent).
- **Commande en lecture seule `controler_valeurs_financieres`** : par table, colonne et motif, les identifiants des lignes qui ne sont pas lisibles ; sort en erreur s'il y en a. **À lancer sur chaque base réelle avant de migrer.**
- **Migrations** `md_finance.0006_taux_decimal`, `md_reg.0005_taux_honoraires_decimaux`, `md_travaux.0006_montant_os_decimal` : contrôlent d'abord, **REFUSENT de s'appliquer** s'il reste une valeur illisible, hors des bornes, négative ou (pour un champ obligatoire) absente ; rien n'est effacé ni deviné ; une seule transaction par migration. Les vides facultatifs du mandat deviennent NULL. **Retour arrière** testé : colonnes de nouveau en texte (mêmes valeurs ; `montant_os` revient entier, les centimes saisis depuis sont arrondis : à connaître avant de revenir en arrière).
- Adaptés : formulaires du prêt et du mandat (lecture partagée, erreur sans répéter la saisie), fabrique des tests « ancien schéma », test d'un ancien chantier qui fabriquait un prêt avec un taux de remplissage non numérique (c'était un cas que la nouvelle migration refuse, à raison).

**Effet sur l'existant :** un prêt dont le taux est un texte non numérique (« taux fixe 2% »), un taux supérieur à 100, un taux vide, un honoraire négatif ou un montant d'ordre de service négatif **bloque la migration** tant qu'il n'est pas corrigé depuis l'application. **Non vérifié :** une base réelle (aucune n'existe à ce jour).

**Défaut trouvé en chemin dans mon propre nettoyage de tests :** un `TransactionTestCase` qui fabrique des données « ancien schéma » laissait derrière lui les lignes des tables **sans propriétaire** (types de travaux, biens…) ; elles polluaient les tests suivants. Le nettoyage mémorise désormais l'existant et supprime exactement ce que le test a créé. **Révélateur de D4 :** ces tables ont des unicités globales (`FICHE_TYPE_TRAVAUX.designation`, `FICHE_ORDRE_SERVICE.email_destinataire`) qui empêchent même de fabriquer deux lignes.

**Preuves :** 41 tests (écrits avant le code) ; **24 sabotages détectés** (bornes, décimales, unités, négatif, absent, refus supprimé, absence de réécriture, résumé, contraintes retirées ou affaiblies sur les trois tables, contrôle d'une colonne retiré, formulaire qui répète la valeur, commande qui n'échoue plus, qui affiche les valeurs, qui écrit) ; un sabotage visait du **code mort** (branche « taux vide » du formulaire, jamais atteinte car le champ est obligatoire) : la branche est supprimée.

## IAM — gestion des organisations et des accès niveau SaaS (mission du 2026-12-01)

D2 est **levée par étapes** (réponse du responsable, 2026-12-01) : on passe d'« une agence par utilisateur, trois rôles fixes » à plusieurs agences par utilisateur, des rôles configurables, des équipes et des portefeuilles, **sans rien remplacer d'un seul coup** : `Membre.role` reste la source tant que l'incrément suivant n'a pas migré les membres.

| Incrément | Contenu | Statut | Preuve |
|---|---|---|---|
| IAM-1 modèle de permissions et refus par défaut | `Permission`, `RoleDefini` (rôle système si `organisation` vide, sinon rôle d'agence), catalogue `core/catalogue.py` (4 permissions : `donnees.lire`, `donnees.ecrire`, `donnees.supprimer`, `equipe.gerer`), fonction unique `core.autorisation.peut(user, permission, organisation=None)`. Les trois rôles actuels deviennent des rôles système au contenu identique aux règles codées avant : **aucun changement de comportement**. `core/middleware.py` et `gerant_requis` décident par `peut`. Le catalogue est (re)posé après chaque `migrate` par `post_migrate` (rejouable, ignoré si les tables n'existent pas : retour arrière de migration). Migration `core.0004` : création de deux tables, aucune donnée existante touchée | **TESTED** | `tests/test_permissions_iam.py` (17 tests, rouges avant : module absent). Suite complète : 1 588 tests OK (16 ignorés) sur SQLite ; `ruff` propre ; `makemigrations --check` : seule la migration `auth` 0013 déjà connue |
| IAM-2 rôles d'agence configurables | `Membre.role_agence` (clé étrangère nullable, migration `core.0010`, réversible, aucune ligne modifiée) PAR-DESSUS le rôle système (repli : lecture seule). `core/roles_agence.py` : le gérant crée un rôle (nom unique par agence, 20 au plus) parmi les permissions **délégables** (lecture, écriture, suppression, valider une tâche ; jamais la gestion de l'équipe, les tâches sensibles ni l'autonomie), l'attribue à un membre non gérant, le supprime (ses membres repassent en lecture seule). `peut` et `role_et_permissions` honorent le rôle d'agence (refus si le rôle n'est pas celui de l'agence du membre) ; pages `/XXL-IMMO/equipe/roles/` et sélecteur sur la page d'équipe. Écart au plan initial (« `Membre.role` → `RoleDefini` ») : choisi pour ne pas migrer la colonne `role` dont dépendent les règles « dernier gérant » | **TESTED** | `tests/test_roles_agence.py` (16) ; suite 2897 OK. **Limites** : pas de rôle composé de plusieurs rôles ; l'audit journalise l'attribution mais pas la création de rôle |
| IAM-3 plusieurs agences par utilisateur | **FAIT (2026-12-20), C1 à C3**. Chaque fiche porte son agence (C1) ; tous les filtres la lisent (C2) ; un compte peut appartenir à plusieurs agences, une seule ACTIVE à la fois (C3) : `Membre.user` est une clé étrangère (une adhésion par couple compte-agence, `core.0012`), l'agence active est la plus ancienne adhésion ou le choix de la session (valeur jamais crue sans adhésion ; choix jamais repris à une nouvelle connexion), `user.membre` désigne l'adhésion active. Pages `/XXL-IMMO/mes-agences/` (liste, choix) ; un compte à plusieurs agences est conduit au choix à la connexion. **Un compte à plusieurs agences ne se désactive plus globalement** (un gérant couperait ses autres accès) : on le RETIRE de l'agence (`members.retirer`, mêmes garde-fous). **Une adresse qui a déjà un compte peut être invitée** dans une autre agence ; seul ce compte accepte, connecté avec la même adresse, par un POST de confirmation. Les règles D2 (« une agence par compte ») sont levées. **Limites** : le changement d'agence n'est pas journalisé dans l'audit ; la migration `core.0012` ne se défait que s'il n'y a aucun compte à plusieurs agences ; le rôle d'agence, le quota de places et la facturation restent PAR AGENCE (un compte à deux agences compte une place dans chacune) ; non vérifié dans un navigateur | **TESTED** | `tests/test_agence_active.py` (8), `tests/test_agences_multiples.py`, `tests/test_selection_agence.py`, `tests/test_invitation_compte_existant.py` ; suite 2961 OK |
| IAM-3 B : biens et types de bail par agence | **FAIT (2026-12-20)**. `FICHE_BIEN_LOCATIVE_locat` et `TYPE_BAIL` portent leur agence (`md_locative.0011`, désignation unique par agence sans tenir compte de la casse). Écrans : `biens/` et `types-de-bail/` (liste, création, modification, suppression). La suppression est refusée dès qu'une fiche cite l'élément (prêts et états des lieux le citent en CASCADE : contrôle explicite, verrou de ligne). Listes de choix (dossier de travaux, mandat) limitées à l'agence, en gardant la valeur déjà enregistrée. Reprise `core.0013` : rattaché à l'agence qui le cite si UNE seule le cite et si le nom n'est pas déjà pris ; sinon sans agence, donc invisible. **Limites** : les éléments restés sans agence n'ont aucun écran de résolution ; `core/views_graphe.py` lit encore un bien sans filtre d'agence (protégé par `bien_visible`) ; la reprise n'est pas prouvée sur une base peuplée ; non vérifié dans un navigateur | **TESTED** | `tests/test_referentiels_agence.py` (29) ; suite 2991 OK |
| D-IAM-8 : types de travaux et lieux par agence | **FAIT (2026-12-21)**. Mêmes règles que B (`md_locative.0012`, `md_travaux.0008`, reprise `core.0014`) ; écrans `types-travaux/` et `lieux/` ; l'unicité mondiale du type de travaux est remplacée par une unicité par agence. Les pages dossier de travaux et demande de devis ne fuient plus (balayage inter-comptes). Les MODULES restent un catalogue de plateforme accepté. **Reprise complétée** (`core.0015`) : éclatement par agence, fiches parentes prises en compte, prouvée sur base peuplée. **Limites** : un élément cité par aucune fiche, ou seulement par des fiches d'agence inconnue, reste sans agence et invisible ; non vérifié dans un navigateur | **TESTED** | `tests/test_referentiels_travaux.py`, `tests/test_reprise_sur_base_peuplee.py` ; suite 3025 OK |
| IAM-4 agences, équipes, portefeuilles (périmètre d'accès) | modèles sous `Organisation`, rattachement des fiches | NOT_STARTED | — |
| IAM-5 contexte (ABAC) | décision selon agence, portefeuille, bien, sensibilité, état de la mission, action | NOT_STARTED | — |
| IAM-6 sessions et révocation | modèle `SessionUtilisateur` (migration `core.0009`, aucune donnée existante touchée ; ni IP ni navigateur conservés), enregistrée à la connexion, oubliée à la déconnexion ; page « Mes sessions » (fermer une, fermer toutes les autres) ; désactivation d'un membre = **fermeture immédiate** de toutes ses sessions. Les sessions ouvertes AVANT cette migration ne sont pas listées (elles expirent normalement) | **TESTED** | `tests/test_sessions_utilisateur.py` (10) ; la clé de session n'est jamais affichée ; le balayage inter-comptes exclut ce modèle (écrit par chaque connexion) |
| IAM-7 API sécurisées | premier consommateur seulement (ADR-0002), même `peut` côté serveur | NOT_STARTED | — |
| IAM-8 matrice inter-tenant complète | le balayage joue aussi les routes **sans identifiant** (plus de 80 pages) en tant qu'utilisateur d'une autre agence : aucune donnée d'Alice, aucune erreur 5xx. **Il a trouvé une exposition réelle** : 5 formulaires d'ajout listent des biens, types de bail et modules d'autres agences (tables de référence sans propriétaire) — **dette D-IAM-8, acceptée le 2026-12-20** (référentiels partagés sans écran de création), bornée par un test qui échoue si elle s'étend. Diagrammes : `08_IAM_DIAGRAMMES.md` inchangé | **TESTED** (détection) ; **correctif OUVERT** | `tests/test_balayage_inter_comptes.py` (+2) |

**Limites d'IAM-1** : la lecture (`donnees.lire`) existe dans le catalogue mais n'est pas encore exigée par le middleware (comportement actuel conservé : un GET reste permis) ; les permissions ne sont pas encore par module ; un rôle système n'est pas modifiable (le catalogue le remet à l'état de départ à chaque `migrate`) ; `/admin/` reste hors périmètre ; chaque contrôle fait une requête SQL de plus (pas de cache).

## QA — culture de qualité et tests automatisés (mission du 2026-12-01)

| Incrément | Contenu | Statut | Preuve |
|---|---|---|---|
| QA-1 mesure et porte de couverture | `coverage` (branches) en dépendance de développement épinglée (7.18.0), configuration et seuil `fail_under = 94` dans `pyproject.toml` (ligne de base mesurée : 96 %), étape 6 de `scripts/ci.sh` mesurée avec rapports XML et HTML, rapports conservés par la CI même en échec, `docs/QA_STRATEGY.md` (stratégie, matrice de risques, liste des tests critiques) | **TESTED** | `tests/test_ci_contract.py` : 7 tests ajoutés, rouges avant ; `sh scripts/ci.sh` : exit 0, 1 595 tests, 96 % ; même script avec un seuil de 99,9 : exit 2 **et** rapports produits. **Non exécuté ici** : PostgreSQL, restauration réelle, CI sur GitHub |
| QA-2 à QA-6 | voir `docs/QA_STRATEGY.md` § 8 | NOT_STARTED | — |

## PIG — Property Intelligence Graph (mission du 2026-12-01)

| Incrément | Contenu | Statut | Preuve |
|---|---|---|---|
| PIG-1 relations en lecture seule | `core/relations.py` : `chronologie_du_bien`, `cout_des_ordres_de_service`, `travaux_en_attente`, `biens_lies_au_proprietaire`. Aucune table nouvelle, aucune migration. Périmètre par l'auteur de la fiche qui référence le bien (les tables de biens n'ont pas d'agence). Évaluation PostgreSQL contre base de graphe : relationnel confirmé (`docs/architecture/09_PROPERTY_GRAPH.md`) | **TESTED** | `tests/test_relations_graphe.py` : 26 tests, rouges avant (module absent) ; **10 sabotages du code, tous attrapés** (deux ne l'étaient pas au premier passage : tests renforcés) ; `core/relations.py` à 100 % lignes et branches par ses propres tests ; `sh scripts/ci.sh` : 1 620 tests OK, 96 % |
| PIG-2 à PIG-6 | voir `docs/architecture/09_PROPERTY_GRAPH.md` § 5 | NOT_STARTED, décisions requises (§ 6) | — |

**Limites de PIG-1** : « biens liés à un propriétaire » est une **déduction** (aucun lien de propriété n'existe) ; un document n'a pas de date, un bail ne désigne pas de bien : ni l'un ni l'autre n'est dans la chronologie ; le coût ne compte que les ordres de service (les montants de `FICHE_AUTRE_INFOS` existent, non repris, risque de double compte) ; « travaux en attente » = prévision ou en attente (hypothèse à confirmer) ; aucune API de recherche (attend IAM-7) ; performances et gros volumes **non mesurés**.

## LIFE — cycle de vie immobilier unifié (mission du 2026-12-01)

| Incrément | Contenu | Statut | Preuve |
|---|---|---|---|
| LIFE-1 moteur de machines et événements | `core/machine.py` (machines à états immuables, validées à la construction ; `appliquer` sans base ; `effectuer_transition` : état relu sous verrou, enregistré, événement publié dans la même transaction), `core/evenements.py` (événements immuables en table de sortie, abonnés composables, une livraison par abonné, échec sans message, abandon après 5 tentatives), modèles `EvenementMetier` et `LivraisonEvenement` (migration `core.0005`), commande `distribuer_evenements`, machine de référence `md_conformite/cycle.py` (à faire <-> fait). `docs/architecture/10_CYCLE_DE_VIE.md` : les 28 étapes face au code réel, conception composable, plan de migration | **TESTED** | `tests/test_machine_etats.py` et `tests/test_evenements.py` : 56 tests, rouges avant (modules absents) ; **24 sabotages du code, tous attrapés** (un survivant au premier passage : test ajouté) ; `sh scripts/ci.sh` : 1 677 tests OK, 96 %, migrations propres |
| LIFE-2 à LIFE-8 | voir `docs/architecture/10_CYCLE_DE_VIE.md` § 5 | NOT_STARTED, décisions requises (§ 6) | — |

**Limites de LIFE-1** : aucune vue n'est branchée sur la machine, donc **aucun événement n'est publié en production** ; aucun planificateur n'exécute `distribuer_evenements` ; un abonné qui produit un effet externe (courriel) doit être idempotent (garantie « au moins une fois ») ; la concurrence réelle (verrou de ligne) n'est exercée que sur PostgreSQL, **non exécutée ici** ; la piste d'audit n'est pas encore alimentée par les transitions ; 27 des 28 étapes n'existent pas ou sont minimales (aucun entretien métier) ; aucune API (attend IAM-7).

**Rattrapage IAM-1** : la garde de `core/catalogue.py` qui rend `post_migrate` inoffensif pendant un retour arrière de migration n'était pas couverte (ligne 41 non exécutée au rapport de couverture) ; deux tests ajoutés (`tests/test_permissions_iam.py`, 21 tests). Un vrai retour arrière `migrate core 0003` n'a pas été rejoué.

## AUTO — moteur d'autonomie des opérations immobilières (mission du 2026-12-01)

| Incrément | Contenu | Statut | Preuve |
|---|---|---|---|
| AUTO-1 moteur de tâches et scénario « échéance contractuelle » | `core/autonomie.py` (trois niveaux plafonnés par le risque, réglage d'agence journalisé), `core/taches.py` (machine de la tâche : proposer, valider, exécuter, réessayer avec attente croissante, escalader, annuler, rouvrir, reprendre, récupérer, acquitter avec clôture vérifiée), `core/declencheurs.py`, modèles `Tache` et `ReglageAutonomie` (migration `core.0006`), 3 permissions (`taches.valider`, `taches.valider_sensible`, `taches.configurer`), commandes `executer_taches` et `detecter_echeances_conformite`, scénario réel sur les échéances de conformité (`md_conformite/autonomie.py`). `docs/architecture/11_MOTEUR_AUTONOMIE.md` | **TESTED** | 85 tests spécifiques ; **42 sabotages du code, chacun depuis des fichiers d'origine à somme de contrôle vérifiée : 39 attrapés, 3 équivalents** (redondance voulue entre garde et filtre) ; `sh scripts/ci.sh` : voir ci-dessous |
| AUTO-2 et AUTO-7 | écran des tâches et réglage des niveaux ; clôture automatique au « fait » | **TESTED** (2026-12-20) | `tests/test_taches_interface.py`, `tests/test_taches_echeances_conformite.py` |
| AUTO-3 à AUTO-6 | API, notifications, scénarios travaux et incident | NOT_STARTED ou BLOCKED, décisions requises (`11_MOTEUR_AUTONOMIE.md` § 7) | — |

**Limites d'AUTO-1** : aucune interface ni API de tâches ; aucune notification (l'escalade et l'échec sont des événements) ; une tâche n'a pas de responsable désigné, seulement une agence ; aucun planificateur n'exécute les trois commandes ; seules les échéances de conformité sont couvertes (ni baux, ni mandats, ni loyers) ; les scénarios « incident » et « travaux » ne sont pas réalisés ; le verrou de ligne sous concurrence réelle n'est exercé que sur PostgreSQL, **non exécuté ici** ; quelques chemins de course (création concurrente d'une même tâche, tâche prise par un autre processus pendant l'escalade) ne sont pas reproduits sur SQLite.

**Incident de méthode du 2026-12-01** : un premier passage de sabotage a échoué à restaurer les fichiers (variable non découpée par zsh : les sauvegardes n'ont pas été créées) et a laissé quatre fichiers sources mutés cumulativement. Les résultats de ce passage ont été écartés ; les fichiers ont été réécrits à partir du code d'origine, vérifiés par la suite de tests, puis sauvegardés avec somme de contrôle avant de refaire le sabotage.

### PIG-2 (2026-12-01) : graphe des relations, recherche contextuelle, qualité des données, interface

| Incrément | Contenu | Statut | Preuve |
|---|---|---|---|
| PIG-2 | `core/graphe.py` (relations confirmées / suggérées, visibilité d'un bien, chronologie étendue), `core/recherche.py`, `core/qualite_donnees.py`, `core/views_graphe.py`, 4 gabarits, 4 routes, entrée « Recherche » du menu. Aucune migration. `docs/architecture/09_PROPERTY_GRAPH.md` § 7 | **TESTED** | 4 fichiers de tests (86 tests dont volume et isolation) ; **31 sabotages du code, tous attrapés** (4 survivants au premier passage, dont 3 sur l'isolation entre agences : tests ajoutés) ; `sh scripts/ci.sh` : 1 850 tests OK, 96 % ; sauvegardes à somme de contrôle vérifiées avant et après |

**Limites de PIG-2** : voir `09_PROPERTY_GRAPH.md` § 7 (équipements exclus, budget absent, rapprochement par adresse exact, volume non mesuré sur PostgreSQL, pas d'API).

## MAINT — maintenance prédictive (mission du 2026-12-01)

| Incrément | Contenu | Statut | Preuve |
|---|---|---|---|
| MAINT-1 moteur de détection | `core/maintenance.py` : règles (incidents répétitifs, travaux récurrents, retards), statistique de Tukey refusée sous 12 observations, hypothèse de budget annuel refusée sous 3 années, niveau ordinal sans score chiffré, explicabilité complète de chaque alerte, liste de ce qui n'est pas évaluable. Aucune migration. `docs/architecture/12_MAINTENANCE_PREDICTIVE.md` | **TESTED** (moteur seulement) | 29 tests ; **20 sabotages tous attrapés** (2 survivants au premier passage : tests ajoutés) ; `sh scripts/ci.sh` : 1 879 tests OK, 97 % |
| MAINT-2a | tableau de bord en lecture seule (`core/views_maintenance.py`, route `maintenance_tableau`, entrée « Maintenance » du groupe Analyse) : alertes triées, filtre par niveau, calculs refusés, non-évaluable ; aucune règle dans la vue, aucune migration | **TESTED** | `tests/test_maintenance_tableau.py` (13) ; suite complète : 2 échecs **déjà présents avant** (`test_abonnements` suspendu/annulé, `test_graphe_vues` baux à échéance : probablement liés à la date du jour, non traités) |
| MAINT-2b | alerte -> tâche (AUTO-1) : action `maintenance.traiter_alerte` (suggestion, niveau assisté, aucun exécuteur), bouton « Créer une tâche » (écriture requise), « Marquer comme traitée » dont la **clôture est vérifiée par recalcul** de l'alerte dans l'agence de la tâche ; section « Tâches de maintenance » = historique de ce qu'on a fait des alertes. Aucune migration | **TESTED** | `core/maintenance_taches.py`, `tests/test_maintenance_taches.py` (14) ; suite 2840 OK. **Non fait** : conservation des alertes elles-mêmes (une alerte qui revient après clôture ne crée pas de nouvelle tâche) ; **API** (attend IAM-7, ADR-0002) ; AUTO-2 (écran général des tâches) |

**Limites de MAINT-1** : pas d'interface ni d'API ; alertes calculées à la demande, non conservées ; seuils en constantes ; équipements, garanties, factures, inspections, âge, budgets inexistants ou inutilisables ; aucun modèle prédictif ; aucune donnée réelle n'existe, donc rien n'a été évalué sur de vraies données.

## UI — modernisation UX/UI (mission du 2026-12-01)

| Incrément | Contenu | Statut | Preuve |
|---|---|---|---|
| UI-1 navigation, tableau de bord, base du design system | navigation par activités (6 groupes + 3 liens d'usage au lieu de 14 liens plats, seconde barre, test de dérive des clés de menu), recherche globale dans l'en-tête, 9 indicateurs calculés avec leurs liens, composants CSS en jetons seulement, `docs/UX_DESIGN_SYSTEM.md`. Aucune migration | **TESTED** | `tests/test_navigation.py` (21), `tests/test_tableau_de_bord.py` (16) ; **22 sabotages du code tous attrapés** (un « survivant » était une mutation sans effet de ma part, corrigée) ; test de contraste étendu ; suite complète : voir la CI ci-dessous |
| UI-2b modales et formulaires | `<dialog>` natif en amélioration progressive (`static/js/modale.js`, attribut `data-confirmer`, style `.modale`) sur « Désactiver l'accès » et « Révoquer l'invitation » ; formulaire d'invitation de l'équipe passé sur `composants/formulaire.html`. Sans JavaScript, le formulaire part comme avant. Les boutons d'action en ligne (loyers, relances, échéances) restent des formulaires d'un bouton : pas de modale. **Pages d'entrée par groupe : non faites** | **TESTED** (serveur, syntaxe JS, structure) ; **NOT VERIFIED** dans un navigateur (Chrome headless instable ici) | `tests/test_modale.py` (7) ; suite complète verte |

**Changement de comportement à connaître** : les locataires (comme baux, mandats, espace propriétaires) sont à deux clics de l'accueil. Un test existant (`test_the_navigation_leads_to_the_tenants`) a été **modifié** en conséquence, et non supprimé.
