# TEST_STRATEGY — stratégie de test de JIPY66390-ABAD

> **Périmé depuis le 2026-12-01 : voir `docs/QA_STRATEGY.md`** (1 595 tests, couverture mesurée, CI, matrice de risques). Conservé pour l'historique du 24 novembre (78 tests).

Date : 24 novembre 2026. Preuves : **[V]** vérifié par commande ou exécution lors de cette analyse ; **[R]** relevé par relecture, non revérifié. Statuts : CONFIRMÉ PAR LE CODE · OBSERVÉ À L'EXÉCUTION · DÉDUIT · À VÉRIFIER · PROPOSÉ · BLOQUÉ.
Ce document décrit l'état **réel** des tests, puis une stratégie **proposée**. Rien n'y est encore mis en œuvre.

## 1. État réel (OBSERVÉ À L'EXÉCUTION, copie jetable hors du dépôt, Django 6.1.3, Python 3.12)

| Contrôle | Résultat |
|---|---|
| `manage.py test tests` | **78 tests, OK**, 5,6 s (base de test SQLite) |
| `manage.py check` | aucun problème |
| `manage.py makemigrations --check --dry-run` | une seule migration signalée : `auth` 0013 (champs `email` et `password` de `User`), la migration « fantôme » déjà connue et tolérée (`MODERNISATION-code-propositions.md` D4) |
| `manage.py check --deploy` (DEBUG=false) | un seul avertissement réel : `security.W004` (HSTS non configuré) ; `W009` provenait de la clé factice utilisée pour l'essai |

Commande de référence : `PYTHONPATH=. DJANGO_DEBUG=true uv run python manage.py test tests`.

## 2. Ce que les 78 tests couvrent (CONFIRMÉ PAR LE CODE : décompte de `def test_` = 78)

| Fichier | Tests | Invariant ou module protégé |
|---|---|---|
| `tests/test_mandats.py` | 25 | registre des mandats (`md_reg`) : écrans, CSRF, suppression/transformation par POST, unicité par compte |
| `tests/test_ged.py` | 23 | GED (`md_GED`) : stockage privé, téléchargement réservé au propriétaire, validation des fichiers, classeur unique par compte |
| `tests/test_home.py` | 14 | accueil (`annonces/home.py`) : données réelles, « rien d'inventé », échéances |
| `tests/test_data_isolation.py` | 7 | isolation entre comptes (listes, pages de modification et de suppression) |
| `tests/test_design_tokens.py` | 5 | charte et contrastes WCAG AA calculés |
| `tests/test_csrf.py` | 3 | aucune vue exemptée de CSRF |
| `tests/test_pages_smoke.py` | 1 | pages principales servies |

## 3. Ce qui n'est pas couvert (DÉDUIT du décompte par fichier ; à confirmer module par module)

| Zone | Lignes Python | Tests dédiés |
|---|---|---|
| `md_travaux` | ≈ 1 431 | aucun fichier dédié |
| `md_cptable` | ≈ 1 322 | aucun fichier dédié ; isolation **en lecture** des listes seulement (`test_data_isolation.py` : 10 listes). Non testés : accès par id, création avec clés étrangères forgées, suppression |
| `accounts` (inscription, connexion, réinitialisation) | ≈ 1 143 | aucun fichier dédié (connexion exercée indirectement) ; aucun test de limitation des tentatives |
| `md_finance`, `md_extranet`, `md_reg` hors mandats | ≈ 514, 451, 606 | aucun fichier dédié ; **aucun test d'accès par id ni de forge de clé étrangère** (cf. `SECURITY_AUDIT.md` S1 et S2) |
| `md_locative`, `md_etat_lieu`, `md_syndic`, `md_transaction` | ≈ 355, 151, 67, 20 | sans objet : pas d'écran |

Absents du dépôt (CONFIRMÉ PAR LE CODE : aucun fichier de ce type n'est suivi par Git) : intégration continue, hooks de pré-commit, configuration de couverture, tests de bout en bout, tests de charge, tests de sauvegarde/restauration.

## 4. Principes (repris des invariants n° 11 à 19 et du CLAUDE.md)

1. **Tests d'abord** : rouge, puis vert, puis commit local.
2. **Aucun test n'écrit dans le dépôt** ; aucune donnée personnelle réelle dans les tests.
3. **Un incrément = une preuve exécutée**, jamais une affirmation.
4. **Mesurer la couverture avant la porte G8**, pas avant : pas de seuil imposé sans mesure.
5. Ne jamais affaiblir une garantie déjà testée (isolation, fichiers privés, CSRF, aucune action destructive en GET, aucune donnée inventée, unicités par compte, contraste AA).

## 5. Stratégie proposée (PROPOSÉ — aucun élément n'est réalisé)

| # | Action | Valeur | Effort estimé* |
|---|---|---|---|
| T1 | **Test d'isolation générique** : parcourir `urlpatterns`, créer un objet pour le compte A, vérifier que le compte B reçoit 404 sur chaque URL à paramètre. Étend l'invariant n° 11 à tous les modules sans écrire un test par module | très élevée | 3 h |
| T2 | **Test générique « pas d'action destructive en GET »** (invariant n° 14, aujourd'hui limité à mandats et GED) | élevée | 2 h |
| T3 | **Mesure de couverture** (`coverage`, dépendance de développement), sans seuil, pour établir la ligne de base | prérequis G8 | 1 h |
| T4 | **Tests de caractérisation** des modules sans test (`md_cptable`, `md_travaux`, `accounts`) avant tout changement qui les touche | élevée | 4 à 6 h par module |
| T5 | **Garde-fous de configuration** : `check --deploy` et `makemigrations --check` exécutés dans les tests ou la CI (HSTS, migration fantôme `auth` explicitement listée) | moyenne | 2 h |
| T6 | **Intégration continue** minimale (tests + `check` + migrations depuis une base vide) | élevée | 3 h |
| T7 | Tests de **non-régression des requêtes** (`assertNumQueries`) sur les pages de liste | moyenne | 2 h |
| T8 | Test de **restauration de sauvegarde** une fois la sauvegarde en place (BLOQUÉ : hébergement non décidé, REQ-DEC-11) | élevée | à définir |

\* Estimations DÉDUITES ; la capacité du projet est de 6 h par semaine (REQ-DEC-23), soit environ une action par semaine.

## 6. Portes

La couverture et la CI relèvent de **G3 (stabilité/sécurité)** et **G8 (tests)**. Le franchissement de ces portes reste une décision humaine ; ce document ne déclare aucune porte franchie.
