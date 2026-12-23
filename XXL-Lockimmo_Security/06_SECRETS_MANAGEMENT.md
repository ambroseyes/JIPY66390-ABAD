# 06 — Gestion des secrets (SEC-03)

Aucune valeur de secret ici : type, fichier, ligne, empreinte SHA-256 tronquée à 12 caractères (jamais celle d'un secret réel dans ce dépôt).

## Méthode et preuve
- `scripts/balayage_secrets.py --tree` : 0 constat ; les valeurs factices des fixtures de tests sont déclarées par empreinte SHA-256 dans `scripts/balayage_secrets_connus.txt` (une seule liste, 12 caractères au moins).
- Contenu de `XXL-LOCKIMMO_UI_Premium_V2.zip` (suivi) lu en mémoire, 31 fichiers : 0 constat.
- Aucun `.map`, `.env`, `.pem`, bundle suivi. `.env.example` : variables vides ou non secrètes ; `deploy/demo/env.example` : repères « CHANGER… ». `.dockerignore` exclut `.env`, `**/.env*`, `*.sqlite3`, `tests`, `docs`, `.git`. `docker build` non lancé : contenu réel d'une image NOT VERIFIED.
- gitleaks et trufflehog absents (`command -v`) : balayage écrit localement.

## SEC03-01/02/03 — Démarrage production trop permissif — FIXED AND VERIFIED (Moyenne)
- Preuve initiale : en `DJANGO_DEBUG=false`, seule la présence de `DJANGO_SECRET_KEY` était vérifiée ; une valeur d'exemple, courte ou répétitive démarrait ; `DJANGO_ALLOWED_HOSTS` absent retombait sur `localhost`, `*` acceptée ; aucune base choisie → SQLite local silencieux ; identifiants d'exemple dans l'URL de base acceptés.
- Impact : signatures (sessions, jetons) prévisibles, Host non filtré, données dans le disque éphémère d'un conteneur.
- Cause racine : contrôle d'existence au lieu de validité ; défauts permissifs hors DEBUG.
- Correction : `src/controles_demarrage.py` (clé ≥ 50 caractères et ≥ 12 distincts, sans valeur d'exemple ; hôtes obligatoires sans joker ; base explicite sans identifiants d'exemple), appelé par `src/settings.py` hors DEBUG. Messages sans valeur.
- Fichiers : `src/settings.py`, `src/controles_demarrage.py`, `scripts/ci.sh` (étape 5), fixtures de `tests/test_{production_settings,health,public_signup,scalingo,database_settings,en_tetes_securite,ci_contract}.py` (clés aléatoires, base explicite).
- Tests : `tests/test_demarrage_secrets_production.py` et `tests/test_controles_demarrage.py` (valeurs limites 49/50 caractères et 11/12 distincts, clé hexadécimale de 32 caractères avec 10 chiffres distincts au moins, leurres en mots entiers, hôtes `.com`/`*.x.fr`/schéma/port refusés et `.exemple.fr` accepté, clé divulguée refusée via `src/empreintes_compromises.txt`). RED : 14 échecs avant correction. GREEN : 9/9. Modules voisins : 133 tests OK.
- Les fixtures voisines utilisaient `"x"*60` (21 échecs, 9 erreurs après correction) : remplacées par des clés aléatoires, aucune assertion affaiblie.
- Risque résiduel : un secret long et varié mais divulgué passe. Une clé de production existante < 50 caractères fera échouer le prochain démarrage : à vérifier avant déploiement (clé non lue).

## SEC03-04 — Autres surfaces — NOT APPLICABLE
`tests/test_balayage_secrets.py::DepotCourantTests` fait échouer la suite si un motif de secret apparaît dans un fichier suivi.

## Prévention
Voir `21_GIT_SECRETS_AUDIT.md`.
