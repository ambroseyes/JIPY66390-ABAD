# Migrations sous PostgreSQL 16 (P0-17, DB-12, DB-04)

Rejouable : `PATH=<venv>/bin:$PATH PYTHON=<venv>/bin/python sh scripts/migrations_postgresql.sh` (`PG_BIN` si les binaires PostgreSQL 16 ne sont pas dans le `PATH`). Le script crée une instance jetable (127.0.0.1:55433, `trust` local, aucun mot de passe réel ; celui du rôle d'exécution est tiré au hasard), l'arrête et la supprime à la sortie, même en échec. Il s'arrête sous 300 Mo libres. Il ne touche à aucun serveur.

## Ce qui est vérifié (session du 2026-12-23, HEAD 5628280 + ce changement)

| Étape | Résultat |
|---|---|
| `scripts/local_init.sh` étapes 1-2 (propriétaire `abad_owner`, rôle d'exécution `abad_run`), base vide | `migrate` complet sans erreur ; droits appliqués par `demo_roles.py` |
| `check`, `showmigrations --plan`, `migrate --check` | aucun problème, 0 migration en attente |
| Droits du rôle d'exécution | `INSERT` dans `audit_auditevent` accepté ; `UPDATE`, `DELETE`, `TRUNCATE` refusés par DROIT (SQLSTATE 42501) ; écriture ordinaire accordée ; pas de `CREATE` sur le schéma. Propriétaire : `UPDATE` refusé par le déclencheur (seconde défense) |
| Aller-retour md_finance 0009→0007→0009, md_travaux 0009→0008→0009, md_locative 0018→0017→0018, lignes synthétiques | durées 60 et 18 mois → « 60 mois », « 18 mois » → 60, 18 ; montants (100,10 / 20,02 / 120,12 ; 500,00 / 200,00) inchangés ; contraintes CHECK et index identiques avant/après |
| Données anciennes (texte) | « 5ans » → 60, « 18 mois » → 18 |
| Refus voulus | durée « 12jr » : 0008 refusée et colonne ajoutée NON conservée ; montant négatif : md_travaux.0009 refusée |
| `makemigrations --check --dry-run` sur nos applications | code 0 (`tests/test_ci_contract.py`, `OUR_APPS`) |

Gardes réexécutables : `MigrationConsistencyTests.test_our_models_have_no_unmigrated_change` (existant) et `test_the_global_check_reports_nothing_outside_the_known_auth_state` (nouveau : la commande sans argument ne doit citer que `auth`, ce qui couvre aussi les applications absentes de `OUR_APPS` : abonnements, md_conformite, comptes, profils).

## Ce que PostgreSQL fait différemment de SQLite

- **DDL transactionnel** : une migration atomique qui échoue est annulée en entier (vérifié : la colonne ajoutée par 0008 disparaît après le refus). SQLite reconstruit les tables et n'offre pas la même garantie.
- **Verrous** : `ALTER TABLE` prend `ACCESS EXCLUSIVE` (lectures bloquées) ; `AddField` avec défaut constant est instantané depuis PostgreSQL 11, mais `AlterField` de type/`NOT NULL`, `AddConstraint` (CHECK) et `AddIndex` balaient ou verrouillent la table. La bascule md_finance.0009 et les CHECK de md_travaux.0009 sont à jouer hors heures sur de grosses tables.
- **Index** : `AddIndexConcurrently` (`django.contrib.postgres.operations`, migration `atomic = False`) est nécessaire pour indexer une grosse table sans bloquer les écritures. md_locative.0018 utilise `AddIndex` simple : acceptable tant que `echeanceloyer` est petite ; à convertir sinon. Non mesuré ici (tables de test quasi vides).
- **Contraintes** : CHECK vérifiées sur les lignes existantes à l'ajout (échec si une ligne les viole) ; d'où les contrôles préalables des migrations. Casse : l'égalité de texte est sensible à la casse (lié à DB-04).
- **Droits** : tables créées par une migration non accessibles au rôle d'exécution tant que `demo_roles.py` n'est pas relancé.

## DB-04 : état exact

`DJANGO_DEBUG=true manage.py makemigrations --check --dry-run` (sans argument) : **code 1**, et signale uniquement :

```
Migrations for 'auth':
  .../django/contrib/auth/migrations/0013_alter_user_email_alter_user_password.py
    ~ Alter field email on user
    ~ Alter field password on user
```

Origine : `accounts/models.py` modifie à l'exécution le modèle `django.contrib.auth.User` (unicité de `email`, `help_text` de `password`). Aucun de nos modèles n'est signalé. Aucune migration `auth` n'a été créée (décision humaine). Un `makemigrations` sans argument écrirait un fichier dans le venv.

Options (à trancher) :
1. **Retirer le monkeypatch** et garder `auth.User` standard ; unicité de l'e-mail par contrainte sur `Lower(username)`/profil via migration d'une de NOS applications. Impact : migration propre, pas de changement de table `auth_user`. Le moins risqué.
2. **Utilisateur personnalisé** (`AUTH_USER_MODEL`) : correct à long terme mais change toutes les clés étrangères vers l'utilisateur ; sur la base du serveur 148 (déjà migrée avec `auth.User`) c'est une migration lourde, à éviter après mise en service.
3. **Statu quo** : unicité de l'e-mail absente en base, `A@x.fr` ≠ `a@x.fr` sous PostgreSQL ; `makemigrations` global reste en code 1 (masqué par la garde ci-dessus).

## Non prouvé

- Données volumineuses : durée des verrous et de `AddIndex` non mesurées.
- Concurrence (deux transactions) non testée.
- Un seul état de départ testé (base vide) ; pas de rejeu sur une copie de la base du serveur 148.
- Suite complète sous PostgreSQL non lancée ici.
