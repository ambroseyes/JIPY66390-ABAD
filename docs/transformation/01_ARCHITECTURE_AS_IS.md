# 01 — Architecture « as is » (audit en lecture seule)

Date : 22/12/2026 · Branche `livraison/v2-premium` · HEAD `5cc835f` · arbre suivi propre (`git status` : uniquement des fichiers non suivis, PDF/PNG/ZIP à la racine).
Aucun fichier de code, de test ni de migration n'a été modifié. Aucune base n'a été écrite, la suite complète n'a pas été lancée.
Statuts : CONFIRMÉ, VÉRIFIÉ, À VÉRIFIER, BLOQUÉ, REPORTÉ, DÉCISION ATTENDUE. HYPOTHÈSE = non vérifié.
Méthode : scripts AST/`os.walk` à usage unique (hors dépôt), `grep`, lecture de code. « Lignes » = lignes physiques des `.py` hors `migrations/` et hors tests.

Documents réutilisés par renvoi (non recopiés) : `docs/ARCHITECTURE_TO_BE.md`, `docs/livraison/DETTES.md`, `docs/livraison/AVANCEMENT.md`, `docs/livraison/dettes/L3-gerance.md`. Matrice par module : `03_MODULE_AUDIT_MATRIX.md`.

## 1. Applications Django

`INSTALLED_APPS` : `src/settings.py:57-92` (18 applications projet + 6 `django.contrib` + `widget_tweaks`, `phonenumber_field`). VÉRIFIÉ.
Racine des URL : `src/urls.py` ; **`md_syndic` et `md_transaction` n'y sont pas routées** (aucun `include`). VÉRIFIÉ.
`deploy/` n'est **pas** une application Django : aucun `.py`, seulement `demo/` et `local/` (Caddyfile, docker-compose). Il n'est pas dans `INSTALLED_APPS`. VÉRIFIÉ.
Les autres répertoires cités (`accounts`, `identites`, `core`, `profils`, `abonnements`, `annonces`, `audit`, `comptes`) sont tous installés.

Légende des couches : M models · V views · U urls · F forms · S services (module(s) de logique hors vues, sans dossier `services/` sauf mention) · A admin · Sg signals · Pm permissions · Va validators.
Aucune application ne possède de `selectors`, de `policies` ni de `tasks` au sens de fichiers nommés ainsi : `find` ne renvoie que `md_GED/validators.py`. VÉRIFIÉ. (La logique équivalente existe sous d'autres noms : `core/autorisation.py`, `core/taches.py`, `core/scope.py` ; voir §5.)

| Application | Rôle | Fichiers `.py` | Lignes | Migrations (fichiers/lignes) | Couches présentes | Templates (fichiers) | Fichiers de test important l'app / `def test_` qu'ils contiennent* |
|---|---|---|---|---|---|---|---|
| `core` | Agence, membres, rôles, portée par agence, documents juridiques, tâches, graphe, recherche, démo | 84 | 6 669 | 17 / 538 | M V U F S A Sg Pm | 21 | 140 / 2 493 |
| `md_locative` | Gérance : locataires, baux, loyers, règlements, quittances, relances, OCR de bail, entrée, portail | 41 | 5 196 | 18 / 867 | M V U F A | 32 | 69 / 1 350 |
| `md_cptable` | Référentiels comptables, opérations diverses, grand livre (balance, extourne, périodes) | 13 | 2 014 | 11 / 456 | M V U F A | 22 | 29 / 444 |
| `md_conformite` | Échéances de conformité, matrice réglementaire, dossier de preuve | 18 | 1 513 | 6 / 150 | M V U F A | 5 | 29 / 538 |
| `accounts` | Inscription (3 profils), connexion, `EmailAuthBackend` | 19 | 1 344 | 8 / 309 | M V U F A | 21 | 8 / 158 |
| `identites` | Identités externes (OIDC), journal immuable | 27 | 1 241 | 2 / 79 | M V U | 5 | 8 / 137 |
| `abonnements` | Plans, quotas, abonnement, paiements reçus | 22 | 1 188 | 6 / 214 | M V U S | 1 | 13 / 184 |
| `md_finance` | Prêts immobiliers, échéances, simulation | 11 | 1 118 | 8 / 267 | M V U F A | 9 | 25 / 376 |
| `comptes` | Transformations de compte, propriété d'organisation | 21 | 1 088 | 3 / 78 | M V U | 5 | 4 / 93 |
| `md_travaux` | Dossiers de travaux (et nombreux modèles non exposés) | 7 | 1 076 | 9 / 572 | M V U F A | 6 | 27 / 378 |
| `profils` | Profil utilisateur progressif | 17 | 673 | 3 / 62 | M V U F S | 4 | 8 / 96 |
| `md_etat_lieu` | États des lieux | 8 | 671 | 4 / 188 | M V U F A | 3 | 2 / 71 |
| `annonces` | Accueil, « premiers pas », encaissements | 12 | 559 | 1 / 0 | M V U A | 1 | 10 / 243 |
| `md_reg` | Registre des mandats | 7 | 540 | 7 / 208 | M V U F A | 9 | 18 / 335 |
| `md_GED` | Gestion documentaire privée | 9 | 508 | 8 / 289 | M V U F Va A | 8 | 34 / 572 |
| `md_extranet` | Extranet propriétaires | 8 | 466 | 5 / 166 | M V U F A | 7 | 13 / 154 |
| `audit` | Journal d'audit `AuditEvent` | 8 | 229 | 13 / 273 | M S A Sg | 0 | 26 / 779 |
| `md_syndic` | « Copropriété » : 2 modèles à un champ `name` | 5 | 34 | 1 / 28 | M A(vide) V(vide) | 0 | **0 / 0** |
| `md_transaction` | Aucun contenu | 5 | 14 | 0 / 0 | rien | 0 | **0 / 0** |

\* Colonne indicative : un fichier de test qui importe plusieurs applications est compté pour chacune ; les totaux ne s'additionnent pas. Total : 237 fichiers dans `tests/` (dont `factories.py`, `support_*.py`) ; `grep -rn "def test_" tests` = 3 645 définitions (la suite complète annoncée par `docs/livraison/AVANCEMENT.md` compte 3 837 tests, écart dû aux sous-tests et tests hérités, À VÉRIFIER). 12 applications ont en plus un `tests.py` de 2 lignes (gabarit Django vide).
Volume applicatif total : 356 fichiers `.py`, 27 677 lignes (hors migrations et tests). VÉRIFIÉ.

Modules « syndic » et « transaction », état réel (CONFIRMÉ) :
- `md_syndic/models.py:6-18` : `FICHE_COPROPRIETAIRE(name)` et `FICHE_COPROPRIETE(name)` ; ni `RattacheAUneAgence`, ni `user`, ni agence. `views.py` (5 lignes) et `admin.py` (2 lignes) vides ; aucun `urls.py`. Migration `0001_initial.py` (2022-11-07).
- `md_transaction` : `models.py` 4 lignes, `views.py` 2 lignes, `admin.py` 2 lignes, aucune migration, aucun modèle.
- Le seul usage fonctionnel : `FICHE_COPROPRIETE` est référencée par clé étrangère depuis `md_GED/models.py:75` (RESTRICT), `md_finance/models.py:57` (**CASCADE**, nullable) et `md_travaux/models.py:78`. Aucun écran ne crée de copropriété. Aucun test ne cible ces deux applications ; seules deux listes de noms les citent (`tests/test_ci_contract.py:48`, `tests/test_quality_basics.py:13`).
- Écart documentaire : `docs/livraison/dettes/L3-gerance.md` (D-L3-06) parle d'« un seul modèle `FICHE_COPROPRIETE` » ; le code en contient deux.

## 2. Dépendances entre applications

Méthode : analyse AST des `import`/`from` entre applications du projet (hors migrations et tests). Les clés étrangères par chaîne (`"app.Modele"`) ne sont pas comptées. VÉRIFIÉ pour les imports.

Constats :
1. **Une seule composante fortement connexe de 14 applications** (`core`, `audit`, `accounts`, `identites`, `profils`, `abonnements`, `md_reg`, `md_GED`, `md_locative`, `md_extranet`, `md_travaux`, `md_finance`, `md_cptable`, `md_conformite`) : il n'existe pas de sens de dépendance unique. CONFIRMÉ.
2. **`core` est à la fois fondation et agrégateur.** Toutes les applications dépendent de `core` (`md_locative`→`core` : 73 imports de haut de module), mais `core` importe aussi 8 modules métier en haut de module : `core/recherche.py:14-22`, `core/relations.py:22-25`, `core/graphe.py:35-45`, `core/fiche_bien.py:18-20`, `core/qualite_donnees.py:16-20`, `core/maintenance.py:23`, `core/views_graphe.py:36`, `core/demo/*.py`. Ce sont ces modules (recherche transversale, graphe, qualité des données, maintenance, démo) qui créent les cycles `core ↔ md_*`. CONFIRMÉ.
3. Paires en cycle direct (A→B et B→A, imports de haut de module) : `accounts↔identites`, `accounts↔md_reg`, `accounts↔profils`, `audit↔core`, `core↔{md_GED, md_conformite, md_cptable, md_extranet, md_finance, md_locative, md_reg, md_travaux}`, `md_GED↔md_locative`, `md_cptable↔md_finance`, `md_extranet↔md_locative`, `md_locative↔md_reg`, `md_locative↔md_travaux`. CONFIRMÉ (17 paires).
4. **Couplage en entonnoir sur `md_locative`** : importé par `annonces`, `core`, `md_GED`, `md_conformite`, `md_cptable`, `md_etat_lieu`, `md_extranet`, `md_finance`, `md_reg`, `md_travaux`. Il importe en retour `md_GED`, `md_extranet`, `md_reg`, `md_travaux`, `identites`, `audit`, `accounts`. `md_locative` est la plus grosse application métier (5 196 lignes) et la plus connectée. CONFIRMÉ.
5. **Imports tardifs (dans une fonction)** : 10 occurrences — `abonnements/compteurs.py:17,28` et `abonnements/apps.py:12` (vers `core`), `identites/type_compte.py:46` (vers `profils`), `md_GED/apps.py:9` (vers `abonnements`), `md_conformite/models.py:175-177` (vers `audit`), `md_etat_lieu/apps.py:10` (vers `md_locative`), `md_locative/entree.py:113` (vers `core`). Les imports tardifs dans `models.py` de `md_conformite` et dans les `apps.py` sont des contournements de cycle ou d'ordre de chargement (HYPOTHÈSE sur l'intention ; le fait est vérifié).
6. `md_syndic` est importée par 3 applications (GED, finance, travaux) alors qu'elle ne porte aucune règle. Un modèle qui n'est ni agence-scopé ni écran-lié est donc une dépendance de schéma pour trois modules.
7. Contradiction avec `docs/livraison/*` : voir §6.

## 3. Points structurels

| Sujet | Constat | Preuve | Statut |
|---|---|---|---|
| Fichiers > 800 lignes (hors migrations/tests) | **1** : `md_cptable/views.py` (1 021 lignes). Suivants : `md_travaux/models.py` 747, `md_locative/views.py` 675, `md_locative/models.py` 603 | script AST/`wc` | VÉRIFIÉ |
| Fonctions > 50 lignes | **1** sur 356 fichiers : `scripts/restore_drill.py:118` `main` (112 lignes). Aucune dans les applications | script AST (méthodes de classes incluses) | VÉRIFIÉ |
| Classes de vues > 120 lignes | aucune détectée dans `views*.py` à la racine des applications | script AST | VÉRIFIÉ |
| CRUD recopié | `md_cptable/views.py` 1 021 lignes, `md_finance/views.py` 286, `md_travaux/views.py` 131 reposent sur des classes `Create/Update/Delete` à gabarit identique (`md_finance/views.py:72-285`) ; `ConfirmDeleteMixin` mutualise la confirmation | lecture | CONFIRMÉ |
| Suppression sur GET | **Aucune** : les 14 `.delete()` repérés dans des vues sont dans des méthodes `post` (script AST) ; `md_cptable/views.py:80` et `md_locative/views.py:288-289` sous `transaction.atomic()` | script AST | VÉRIFIÉ |
| `print()` de débogage | aucun dans le code applicatif (grep, hors tests/migrations/commandes) | grep | VÉRIFIÉ |
| Séparation lecture/écriture | Pas de couche `selectors`. Lecture et écriture cohabitent dans les vues (`md_cptable/views.py`, `md_finance/views.py`). Exceptions saines : services d'écriture isolés `md_locative/reglements.py`, `md_cptable/grand_livre.py`, `abonnements/services.py`, `abonnements/paiement.py`, `md_etat_lieu/service.py`, `comptes/transformations/*` ; lecture en vues fonctionnelles dédiées `md_cptable/views_grand_livre.py` | lecture | CONFIRMÉ |
| Logique métier dans les gabarits | Peu : 13 usages de filtres arithmétiques/`floatformat`/`add` dans `templates/` et `*/templates/` (affichage). Aucun calcul monétaire repéré dans un gabarit | grep | VÉRIFIÉ pour le motif cherché ; À VÉRIFIER pour une relecture gabarit par gabarit |
| Logique métier dans les vues | À VÉRIFIER sur `md_cptable/views.py` (1 021 lignes) et `md_finance/views.py` : pas de couche de service, validation dans les formulaires ; `docs/ARCHITECTURE_TO_BE.md:12` demande « une couche `services` par domaine » (cible, non atteinte pour ces deux modules) | lecture partielle | À VÉRIFIER |
| Argent : type | `DecimalField` partout dans les modèles monétaires (`md_cptable/models.py:149,152,237,238`, `md_finance/models.py:68,70,105-113`, `abonnements/models.py:22,101,123`, `md_locative/models.py` 11, `md_travaux/models.py` 9, `md_reg/models.py` 4). Aucun `FloatField`. `float()` n'apparaît que dans `core/maintenance.py:205,210` (seuil statistique de Tukey sur `montant_os`) et `md_locative/ocr.py:149` (contrôle de plausibilité) : usage analytique, pas comptable | grep | VÉRIFIÉ |
| Argent : `CharField` | `md_finance/models.py:73` `duree_pret` en `CharField(max_length=20)` (durée, pas montant) | grep | CONFIRMÉ (dette de typage) |
| Atomicité des opérations financières | Règlements de loyer : `transaction.atomic()` + `select_for_update` sur l'échéance (`md_locative/reglements.py:99-100`, `_echeance_verrouillee`). Écritures comptables : `atomic` + verrou du journal pour la numérotation (`md_cptable/grand_livre.py:140-141,163`). Paiements d'abonnement : `atomic` + verrou de l'abonnement (`abonnements/paiement.py:102-103`). `md_finance` (CRUD de prêts/échéances) : aucun `atomic` (`grep atomic md_finance/*.py` vide) ; la table d'amortissement est une donnée saisie, pas un calcul écrit | lecture + grep | VÉRIFIÉ |
| Idempotence | Règlement : clé obligatoire, rejeu renvoie le mouvement (`reglements.py:104-110`), contrainte `UniqueConstraint(bail, cle_idempotence)` conditionnelle (`md_locative/models.py:502`). Écriture comptable : clé par compte (`md_cptable/models.py:223`) + comparaison du contenu (`grand_livre.py:143-150`). Paiement d'abonnement : `UniqueConstraint(fournisseur, reference)` (`abonnements/models.py:106`) + reprise sur `IntegrityError` (`paiement.py:110-114`) + clé unique (`models.py:119`). Relance : `UniqueConstraint(echeance, niveau)` (`md_locative/models.py:326`) | lecture | VÉRIFIÉ en lecture ; tests nommés : `test_grand_livre.py`, `test_paiements.py`, `test_reglements_journal.py` (non exécutés ici) |
| Numérotation comptable | `Max("numero")+1` sous verrou de ligne du journal (`grand_livre.py:117`) ; `select_for_update` est sans effet sous SQLite, la contrainte `ecriture_numero_unique_par_journal` (`models.py:222`) reste le filet | lecture | VÉRIFIÉ ; comportement sous PostgreSQL : **À VÉRIFIER** (suite PostgreSQL non exécutée, cf. `docs/livraison/AVANCEMENT.md`) |
| **Grand livre non alimenté** | `passer_ecriture`, `extourner`, `ouvrir_periode`, `cloturer_periode` ne sont appelées par **aucun code de production** (grep : seules `tests/test_grand_livre.py` et la définition). Les vues du grand livre sont en lecture seule (`views_grand_livre.py` n'importe que `balance` et `detail_du_compte`). Les règlements de loyer n'écrivent pas au grand livre. | grep `passer_ecriture` | CONFIRMÉ |
| Secret en clair | `md_cptable/models.py:113` `cle_privee` stocké en clair (commentaire du code : décision D8, « aucun code ne l'utilise aujourd'hui ») ; saisie en écriture seule (`md_cptable/forms.py:71`) | lecture | CONFIRMÉ ; DÉCISION ATTENDUE (D8) |
| Cascade dangereuse | `md_finance/models.py:57` `copropriete` en `on_delete=CASCADE` : supprimer une copropriété supprimerait les prêts liés. Non atteignable par l'interface actuelle (aucun écran de copropriété ni admin) | lecture | CONFIRMÉ (latent) |
| Base de données | `DATABASES = {'default': database_from_env(DEBUG, BASE_DIR)}` (`src/settings.py:190`) : choisie par l'environnement via `src/dburl.py` ; `LOGGING` défini (`settings.py:289`) ; `Dockerfile`, `Procfile`, `.github/workflows/ci.yml` présents | lecture | VÉRIFIÉ |
| Clé unique d'e-mail | Pas de contrainte en base sur `auth_user.email` (aucune contrainte dans `accounts/migrations`) ; tests d'évaluation sans migration appliquée (`tests/test_p1_unicite_email_base.py:1-4`) | grep | CONFIRMÉ (D-P1-07, REPORTÉ/DÉCISION) |

## 4. Principaux écarts internes à l'architecture cible

Cible : `docs/ARCHITECTURE_TO_BE.md` (monolithe modulaire, règles dans `services`, vues fines). Réalité : monolithe modulaire sans frontière de dépendance (§2), services propres dans les domaines récents (loyers, grand livre, abonnements), CRUD recopié dans les domaines anciens (`md_cptable`, `md_finance`, `md_travaux`, `md_extranet`).

## 5. Équivalents « couches » hors nommage standard

`core/autorisation.py`, `core/catalogue.py` (permissions), `core/scope.py` (`fiches_de_l_agence`, portée par agence), `core/taches.py` (331 lignes, tâches affichées — pas de file asynchrone ; `grep tasks*` vide), `core/pannes.py` (traduction des pannes de base), `core/concurrence.py`. Existence VÉRIFIÉE ; leur adéquation n'est pas auditée ici.

## 6. Écarts avec la documentation existante

Chaque ligne : affirmation du document, constat du code.

| Document | Affirmation | Constat | Statut |
|---|---|---|---|
| `docs/ARCHITECTURE_AS_IS.md` (24/11/2026) | « SQLite en dur » (§1) | `database_from_env` (`src/settings.py:190`) | **Contredit** (document périmé) |
| idem | « Aucun Dockerfile, CI, … ; pas de `LOGGING` » (§1) | `Dockerfile`, `Procfile`, `.github/workflows/ci.yml`, `LOGGING` (`settings.py:289`) existent | **Contredit** |
| idem | 142 `.py`, ≈ 5 800 lignes, 78 tests (§2, §8) | 356 `.py` applicatifs, 27 677 lignes, 237 fichiers de test | **Périmé** |
| idem | « Aucune notion d'organisation ou d'agence » (§4) | `core` : agence, membres, rôles, `RattacheAUneAgence` (`md_cptable/models.py:15`) | **Contredit** |
| idem | `md_locative`, `md_etat_lieu` « non routées », « SQUELETTE » (§3) | `src/urls.py` inclut `md_locative` et `md_etat_lieu` (ligne 32) ; `md_locative` : 41 fichiers, 9 modules de vues, 69 fichiers de tests ; `md_etat_lieu` : `service.py`, formulaires, vues | **Contredit** |
| idem | « 11 suppressions en GET restent » (§9) | 0 : toutes en `post` (script AST) | **Contredit** |
| idem | « `md_syndic` 2 modèles, SQUELETTE ; `md_transaction` VIDE » | exact | Confirmé |
| idem | `md_cptable` : « aucune écriture comptable » ; `debit`/`credit` en texte | `EcritureComptable`, `LigneEcriture` en `DecimalField` ; mais **aucun appelant de production** pour les écritures (§3) | Partiellement périmé |
| idem | md_extranet « CASSÉ » à l'inscription | `md_extranet/views.py:198` : inscription déclarée indisponible ; plus de lecture de `extranet_infos.username` (grep vide) | **Périmé** (corrigé) |
| `docs/ARCHITECTURE_REFERENCE.md` | HEAD `2c8973a` ; applications et rôles | HEAD actuel `5cc835f` ; liste d'applications et rôles conformes à `INSTALLED_APPS`. N'indique pas que `deploy/` n'est pas une application | Rôles **conformes** ; en-tête périmé |
| idem | « Aucun doublon : un seul modèle d'utilisateur » | `django.contrib.auth.User` seul ; `AUTH_USER_MODEL` absent de `src/settings.py` (grep vide) : modèle `User` par défaut | Confirmé |
| `docs/FEATURE_INVENTORY.md` (24/11/2026) | MOD-01 `md_locative` « EN COURS … 10 autres modèles sans écran » ; MOD-03 « 2 modèles (un nom chacun) » ; MOD-05 « VIDE » | Datation antérieure aux lots L1-L4 ; MOD-03 et MOD-05 exacts | Mixte, périmé pour la gérance |
| `docs/livraison/dettes/L3-gerance.md` D-L3-06 | « un seul modèle `FICHE_COPROPRIETE` » | deux modèles (`FICHE_COPROPRIETAIRE` en plus) | **Contredit** (mineur) |
| `docs/livraison/AVANCEMENT.md` | « `md_syndic` et `md_transaction` : documentés, non développés » | exact | Confirmé |
| `docs/IMPLEMENTATION_STATUS.md:53,64` | « `md_locative` … n'ont pas de vues (3 à 6 lignes) » | `md_locative` : 5 196 lignes  | **Périmé** (journal historique, non daté en tête) |
| `docs/ARCHITECTURE_TO_BE.md:12` | « une couche `services` par domaine ; vues fines » | cible, non atteinte pour `md_cptable`, `md_finance`, `md_travaux` | Écart assumé (cible) |

## 7. Limites de cet audit

Aucune exécution de la suite ni de PostgreSQL ; aucune relecture ligne à ligne de `core/` (6 669 lignes) ni de `md_locative/` ; clés étrangères par chaîne non comptées dans le graphe ; couverture mesurée : non (À VÉRIFIER, `pyproject.toml` et `ci.yml:120-121` configurent `coverage`) ; gabarits non audités un par un ; performances (N+1) non mesurées.
