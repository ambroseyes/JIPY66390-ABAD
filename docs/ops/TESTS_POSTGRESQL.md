# Suite de tests complète sur PostgreSQL 16 (instance éphémère)

Objet : exécuter **toute** la suite (`manage.py test tests`, sans `--parallel`) sur un vrai PostgreSQL 16, sans toucher à aucune base existante, et en conserver le journal.

## Commande

```sh
PYTHON=.venv/bin/python sh scripts/tests_postgresql.sh
```

Variables facultatives : `PG_PORT` (défaut 55432), `PG_DIR` (dossier jetable, doit ne pas exister ; défaut : dossier temporaire), `PG_LOG` (journal conservé, défaut `reports/tests_postgresql.log`), `PG_BIN` (binaires PostgreSQL 16 ; défaut Homebrew), `PG_LOCALE` (défaut `fr_FR.UTF-8`, qui fait trier et comparer le texte comme en exploitation). Un argument remplace le libellé des tests (`tests` par défaut) pour rejouer un module.

Ce que fait le script : `initdb` (authentification `trust`, aucun mot de passe) dans le dossier jetable, démarrage sur **127.0.0.1 seulement** plus une socket Unix dans ce dossier, création d'un rôle `abad_test` (LOGIN, CREATEDB, non super-utilisateur), exécution de la suite avec `DJANGO_DATABASE_URL` pointant vers elle, puis arrêt de l'instance et suppression du dossier **même en cas d'échec ou d'interruption**. Durée : environ 14 minutes. Le code de sortie est celui de la suite.

## Ce que le résultat prouve

- Les migrations s'appliquent de bout en bout sur PostgreSQL 16, y compris les retours en arrière testés.
- Les tests qui sont **ignorés sous SQLite** (verrous de ligne, vraie concurrence en fils, déclencheurs d'ajout seul de l'audit) s'exécutent réellement.
- Les requêtes de la suite sont acceptées par PostgreSQL : `SELECT … FOR UPDATE` avec jointures, tailles de colonnes (`varchar(n)` appliqué), contraintes et index uniques vérifiés à la création, tri et casse de la locale choisie.
- Le nombre de tests ignorés est affiché dans la dernière ligne du journal.

## Ce qu'il ne prouve pas

- Pas une recette de l'**exploitation** : une instance locale `fsync=off`, sans TLS, sans rôle d'exécution restreint (voir `docs/ops/POSTGRESQL.md` §2 pour ce dispositif), sans volumétrie réelle, sans réseau.
- Pas la tenue en charge ni les plans de requête sur de gros volumes.
- Pas la concurrence au-delà de ce que les tests de fils exercent (2 à quelques fils).
- Pas la compatibilité avec une autre version majeure de PostgreSQL, ni avec un hébergeur donné.
- Pas la couverture mesurée (le script n'utilise pas `coverage`).
- Un seul passage : une exécution verte n'exclut pas un test sensible à l'ordre ou au temps ; la suite n'est pas rejouée en ordre aléatoire.

## Écrire un test sous PostgreSQL

- Un `TransactionTestCase` vide d'ordinaire toutes les tables, dont l'audit, que PostgreSQL protège (déclencheur sur `TRUNCATE`) : il désactive `_fixture_teardown` et supprime lui-même ses lignes (`tests/support_nettoyage.py` : `supprimer_brut`, `RetireLesMembresCrees`).
- Les tests de migration qui reviennent en arrière supposent une base sans appartenance en double : un test de concurrence ne laisse donc pas de `Membre` derrière lui.
- Les colonnes ont leur taille (`varchar(n)`) : une valeur d'essai plus longue est refusée, SQLite l'acceptant.
