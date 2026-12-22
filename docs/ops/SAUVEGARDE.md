# Sauvegarde chiffrée et restauration (P0-18)

Principe : **une sauvegarde qu'on n'a jamais restaurée n'est pas une sauvegarde.** Deux chaînes coexistent :

- `scripts/sauvegarde.sh` / `scripts/restauration.sh` : sauvegarde **chiffrée** de la base (cette page). C'est la chaîne à planifier.
- `scripts/backup.sh` / `scripts/restore.sh` / `scripts/restore_drill.sh` : chaîne antérieure **non chiffrée** (base + fichiers téléversés, exercice complet). Elle reste utile pour les fichiers de `DATA_DIR`, que la chaîne chiffrée ne couvre pas encore.

**État réel : rien n'est installé sur le serveur 192.168.88.148, aucune planification n'est active, aucune copie hors machine n'existe.** Ce dépôt ne contient que les scripts, la preuve (test) et des modèles d'unité à installer.

## Stratégie

1. `pg_dump --format=custom --no-owner --no-privileges`, envoyé **directement** à `openssl enc -aes-256-cbc -pbkdf2 -iter 600000` : aucun dump en clair n'est écrit sur le disque.
2. Contrôle de relecture avant d'annoncer le succès : le fichier est redéchiffré, son empreinte calculée, et `pg_restore --list` doit le lire.
3. Fichiers produits (droits 600, dossier refusé s'il est modifiable par d'autres ou situé dans le dépôt) : `abad-AAAAMMJJTHHMMSSZ.dump.enc` (heure UTC), `….dump.enc.sha256` (somme du fichier chiffré, au format `shasum -c`), `….dump.clair.sha256` (somme du dump en clair).
4. Rotation : `SAUVEGARDE_RETENTION` (défaut 14) sauvegardes conservées, les plus anciennes sont supprimées après un succès.
5. Journal horodaté UTC sur stderr et dans `SAUVEGARDE_JOURNAL` : ni URL, ni mot de passe, ni phrase de passe. Code de sortie non nul au moindre échec, fichiers partiels retirés.

**Outil de chiffrement : `openssl` seul** (`age` et `gpg` sont absents de la machine de développement ; rien n'a été installé). Inconvénient connu : `openssl enc` ne **authentifie** pas le chiffré (pas d'AEAD). L'altération est détectée par la somme du fichier chiffré **et** par la somme du dump en clair après déchiffrement ; mais quelqu'un qui peut réécrire le fichier **et** ses deux sommes n'est pas détecté. Si la sauvegarde sort de la machine, préférer `age` (authentifié, clé publique) : **à décider**.

### Phrase de passe

Lue uniquement dans `SAUVEGARDE_PASSPHRASE_FILE` (fichier en mode 600, **hors dépôt**, 16 caractères au moins) ou, à défaut, dans la variable `SAUVEGARDE_PASSPHRASE`. Jamais en argument de commande. **Sans cette phrase, les sauvegardes sont irrécupérables** : la conserver séparément des sauvegardes (coffre de mots de passe du propriétaire), et la remplacer = ré-chiffrer ou garder l'ancienne pour les anciennes sauvegardes.

```sh
umask 077; mkdir -p ~/.config/abad
head -c 32 /dev/urandom | base64 > ~/.config/abad/phrase_sauvegarde     # une seule fois ; la noter dans le coffre
```

## Sauvegarder à la main

```sh
DJANGO_DATABASE_URL="postgresql://…" \
SAUVEGARDE_DIR=~/abad-sauvegardes-chiffrees \
SAUVEGARDE_PASSPHRASE_FILE=~/.config/abad/phrase_sauvegarde \
SAUVEGARDE_RETENTION=14 \
  bash scripts/sauvegarde.sh      # affiche le chemin du fichier .dump.enc
```

Les outils clients PostgreSQL doivent être de version **au moins égale** à celle du serveur (`pg_dump` refuse sinon).

## Restaurer, pas à pas

1. Récupérer les trois fichiers `abad-….dump.enc`, `….dump.enc.sha256`, `….dump.clair.sha256` et la phrase de passe.
2. Choisir une base **cible inexistante** (de préférence) ou vide. Ne jamais viser la base en service.
3. Lancer :
   ```sh
   SAUVEGARDE_FICHIER=/…/abad-AAAAMMJJTHHMMSSZ.dump.enc \
   RESTORE_DATABASE_URL="postgresql://…/base_restauree" \
   SAUVEGARDE_PASSPHRASE_FILE=~/.config/abad/phrase_sauvegarde \
   RESTAURATION_CREER=oui \
     bash scripts/restauration.sh
   ```
   Garde-fous, tous **avant** la moindre écriture : somme du fichier chiffré (échec : code 4) ; déchiffrement et somme du dump en clair (clé incorrecte : code 5) ; dump lisible (4) ; base cible inexistante sans `RESTAURATION_CREER=oui`, ou **non vide** sans `RESTAURATION_ECRASER=oui` (3). Restauration en **une seule transaction** : tout ou rien.
4. Redonner leurs droits aux rôles (les rôles ne sont pas dans la sauvegarde) : `psql … -v app_role=… -v db=… -f scripts/postgresql_roles.sql`.
5. Contrôler : `python manage.py migrate --check` sur la base restaurée ; comparer les effectifs de quelques tables avec la dernière valeur connue ; se connecter à l'application sur la base restaurée **avant** de basculer le trafic.
6. Fichiers téléversés : `scripts/restore.sh` (chaîne non chiffrée) ou copie de `DATA_DIR` ; non couverts par la chaîne chiffrée.

## Planifier (modèles, NON installés)

- systemd : `docs/ops/abad-sauvegarde.service.exemple` + `abad-sauvegarde.timer.exemple`.
- cron : `docs/ops/abad-sauvegarde.cron.exemple`.

Les chemins sont des variables à remplacer (`@…@`). Utilisateur dédié, rôle PostgreSQL en lecture seule pour `DJANGO_DATABASE_URL`, secrets dans des fichiers 600. Après installation, **vérifier le premier cycle** (fichier créé, journal sans erreur) et **rejouer une restauration** ; une alerte en cas d'absence de sauvegarde récente est à prévoir.

## Objectifs : PROPOSITIONS, à décider par le propriétaire

| Sujet | Proposition (non décidée) | Conséquence |
|---|---|---|
| RPO (perte de données maximale) | 24 h pour commencer (une sauvegarde par nuit) ; 1 h exigerait l'archivage des journaux WAL (PITR), non mis en place | à la panne, jusqu'à 24 h d'écritures perdues |
| RTO (délai de remise en service) | 4 h | la restauration d'un jeu synthétique d'environ 1 Mo prend 1 à 2 s ; **le temps réel dépendra du volume et du serveur et n'est pas mesuré** |
| Rétention | 14 quotidiennes (valeur par défaut du script) ; on a déjà évoqué 30 quotidiennes + 12 mensuelles : la rétention mensuelle n'est pas implémentée | durée à accorder avec la politique de conservation et le RGPD (une donnée effacée reste dans les sauvegardes jusqu'à expiration) |
| Stockage hors machine | **À DÉCIDER** (hébergeur, pays — UE recommandée —, compte, droits). Aucune destination distante n'est choisie ni configurée | tant qu'il n'y en a pas, une perte de la machine ou du disque perd aussi les sauvegardes |
| Gestion de la phrase de passe | **À DÉCIDER** (qui la détient, où, rotation) | perte de la phrase = sauvegardes illisibles |
| Outil de chiffrement | `openssl` (disponible), ou `age` si la sauvegarde sort de la machine | voir plus haut |

## Preuve obtenue (instance PostgreSQL 16.14 éphémère, données synthétiques)

`tests/test_sauvegarde_restauration.py` démarre une instance temporaire (127.0.0.1, port libre, `trust`), applique les migrations, crée un jeu synthétique (`scripts/jeu_synthetique.py` : 3 agences, 6 baux, 24 échéances, écritures et lignes comptables, événements d'audit), puis vérifie :

- le fichier est bien chiffré (en-tête `Salted__`, ni `PGDMP` ni adresse du jeu de données en clair) et en mode 600 ;
- restauration dans une seconde base : **mêmes 118 tables, mêmes effectifs et même empreinte MD5 des valeurs, table par table** (779 lignes au total lors de la mesure) ;
- **mauvaise phrase de passe** refusée (code 5), base cible non créée ;
- **un octet modifié** : refusé (code 4), base cible non créée ; même si la somme du fichier chiffré est recalculée, la somme du dump en clair le trahit ;
- base non vide, base inexistante sans option : refusées (code 3) ;
- aucun secret ni URL dans la sortie ni le journal ; configuration dangereuse refusée (phrase de passe absente, trop courte, fichier lisible par les autres, dossier dans le dépôt) ; échec de `pg_dump` : code non nul, aucun fichier restant ; rotation conforme.

Le test **se saute** (raison affichée) si PostgreSQL ou `openssl` manque. L'instance et ses dossiers sont supprimés à la fin.

## Non prouvé

- Aucune sauvegarde ni restauration sur le serveur 192.168.88.148 ; aucune planification installée ; aucune copie hors machine.
- Temps de restauration sur un volume réel, donc RTO non vérifié ; RPO sans objet tant que rien ne tourne.
- Fichiers téléversés (`DATA_DIR`, `media`, `private_media`) : non couverts par la chaîne chiffrée.
- Authenticité de la sauvegarde (voir limite d'`openssl enc`) ; compatibilité avec une autre version majeure de PostgreSQL ; PITR ; gros volumes.
- Plateformes autres que macOS (scripts écrits en bash, outils POSIX ; non essayés sous Linux).
- Les scripts supposent `PYTHON` capable d'importer `src/dburl.py` (aucune dépendance Django).
