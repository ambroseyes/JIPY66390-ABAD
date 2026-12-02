# Sauvegarde et restauration (R4.4)

Principe : **une sauvegarde qu'on n'a jamais restaurée n'est pas une sauvegarde.** Cette phase livre donc trois choses : sauvegarder, restaurer, et un exercice qui enchaîne les deux et compare le résultat.

Décision D4 : agnostique. Rien ici ne dépend d'un hébergeur. Les scripts exigent les outils clients PostgreSQL (`pg_dump`, `pg_restore`, `psql`), dans une version **au moins égale** à celle du serveur.

## Sauvegarder

```sh
BACKUP_DIR=/dossier/privé/hors/du/dépôt \
DATA_DIR=/data \
DJANGO_DATABASE_URL="postgresql://…" \
  sh scripts/backup.sh          # affiche le dossier créé : abad-AAAAMMJJTHHMMSSZ
```

Produit `base.dump` (format personnalisé), `fichiers.tar.gz` (si `DATA_DIR` est défini : fichiers téléversés et documents privés) et `SHA256SUMS`. Droits privés (`umask 077`). Une sauvegarde interrompue est retirée : un dossier partiel ne ressemble jamais à une sauvegarde valable. Le mot de passe passe par l'environnement du processus (`scripts/with_pg_env.py`), jamais par un argument de commande.

## Restaurer

```sh
BACKUP=/dossier/abad-AAAAMMJJTHHMMSSZ \
RESTORE_DATABASE_URL="postgresql://…/base_vide" \
RESTORE_DATA_DIR=/data \
  sh scripts/restore.sh
psql … -v app_role=… -v db=… -f scripts/postgresql_roles.sql   # redonner leurs droits aux rôles
```

Garde-fous, dans cet ordre : (1) **intégrité** vérifiée avant toute écriture : un fichier altéré, manquant ou en trop fait refuser la restauration (code 4) ; (2) la base cible doit être **vide** : jamais d'écrasement (code 3) ; (3) restauration en **une seule transaction** (tout ou rien) ; (4) les fichiers ne sont extraits que dans un dossier vide.

## L'exercice de restauration

```sh
DJANGO_DATABASE_URL="postgresql://…"   # rôle avec CREATEDB ; jamais la base de production elle-même
  sh scripts/restore_drill.sh
```

Il crée des bases de contrôle, migre une source, la peuple (comptes, agence partagée, fiche, événements d'audit, fichiers), la sauvegarde avec `backup.sh`, la restaure avec `restore.sh`, puis compare : mêmes effectifs dans **toutes** les tables ; déclencheurs d'ajout seul de l'audit présents **et efficaces** ; `migrate --check` propre ; fichiers identiques (empreintes) ; écriture possible ensuite (séquences) ; sauvegarde altérée refusée ; base non vide refusée. Il fait partie de la suite de tests (`tests/test_backup_restore.py`) dès que PostgreSQL et ses outils clients sont disponibles ; il se saute sinon (SQLite), ou si les outils clients sont plus anciens que le serveur (code 77).

**Les bases de contrôle ne sont pas supprimées** : leurs noms sont affichés, à retirer après vérification (`dropdb`).

## Vérifié (PostgreSQL 16.14 local jetable)

- Exercice complet réussi : 73 tables, 386 lignes identiques ; déclencheurs restaurés et efficaces ; migrations à jour ; fichiers identiques ; insertion possible après restauration ; altération et base non vide refusées ; droits privés sur la sauvegarde.
- **Sabotage volontaire** (sauvegarde qui omettrait les données d'audit) : l'exercice échoue en signalant `audit_auditevent : 3 → 0`. Il détecte donc une sauvegarde incomplète.
- Suite complète : 270 tests OK sur PostgreSQL (exercice inclus) et sur SQLite.
- Un défaut a été trouvé et corrigé en écrivant les tests : une apostrophe dans un message `${VAR:?…}` empêchait l'analyse du script par le `sh` de macOS (bash 3.2).

## Non vérifié, et décisions qui restent à prendre

- **Objectifs de reprise (D11)** : combien de données peut-on perdre (RPO), en combien de temps doit-on repartir (RTO) ? Non fixés ; la **fréquence** et la **durée de conservation** des sauvegardes en dépendent. Aucune planification (cron, CI planifiée) n'est installée.
- **Chiffrement et copie hors site (D12)** : une sauvegarde contient des données personnelles (comptes, adresses e-mail, documents). Ces scripts ne la **chiffrent pas** et ne la **copient nulle part** : à chiffrer (par exemple avec `age` ou `gpg`, non essayés ici) et à stocker dans un lieu distinct de la base, dans l'UE. Une sauvegarde sur le même disque que la base ne protège pas d'une perte du disque.
- **Droit à l'effacement et sauvegardes** : une donnée supprimée de la base reste dans les sauvegardes jusqu'à leur expiration ; la durée de conservation doit être cohérente avec la politique de conservation et le RGPD (question à poser au juridique, comme pour la durée de conservation de la piste d'audit).
- **Restauration d'une version majeure PostgreSQL différente**, **volumes importants**, **restauration partielle**, **retour à un instant précis (PITR)** : non essayés. Les services gérés offrent souvent leurs propres instantanés, à évaluer au choix de l'hébergeur.
- Les rôles (création, mots de passe) ne sont pas dans la sauvegarde (`--no-owner --no-privileges`) : à recréer, puis `scripts/postgresql_roles.sql`.
- Sessions, caches et fichiers hors `DATA_DIR` ne sont pas sauvegardés. La base SQLite de développement n'est pas couverte (copier le fichier suffit).
- L'extraction des fichiers repose sur `tar` (qui refuse les chemins absolus et `..` par défaut) ; le comportement face à une archive malveillante n'a pas été testé : la vérification d'intégrité n'authentifie pas l'origine de la sauvegarde (une empreinte stockée à côté du fichier ne protège pas d'un attaquant qui peut modifier les deux).
- Le job PostgreSQL de la CI n'exécutera l'exercice que si les outils clients du runner sont assez récents ; jamais vérifié (dépôt non poussé).


## Objectifs proposés et adoptés comme cible (D-SAAS-4, décision du 2026-12-03)

Ce sont des **objectifs**, pas des garanties : rien ci-dessous n'est encore mis en œuvre automatiquement. Ils sont à confirmer avec vos clients.

| Objectif | Valeur cible | État |
|---|---|---|
| Perte de données maximale (RPO) | 24 h au départ, puis 1 h avec archivage des journaux PostgreSQL | sauvegarde manuelle seulement : `sh scripts/local.sh sauvegarde` |
| Durée de remise en service (RTO) | 4 h | restauration documentée et éprouvée ci-dessus ; temps non chronométré |
| Chiffrement | sauvegarde chiffrée avant toute copie hors machine | **à faire** (aujourd'hui : fichier privé, droits 600, non chiffré) |
| Copie hors site | chez un hébergeur européen, hors de la machine | **à faire** |
| Rétention | 30 sauvegardes quotidiennes et 12 mensuelles | **à faire** (purge non automatisée) |
| Exercice de restauration | chaque trimestre, dans une base temporaire, avec comptage des tables et des lignes | fait une fois le 2026-12-02 ; non planifié |

Prochaines étapes, par ordre : planifier la sauvegarde (cron ou launchd), la chiffrer, ajouter la purge selon la rétention, puis la copie hors site, puis le rappel trimestriel de l'exercice.
