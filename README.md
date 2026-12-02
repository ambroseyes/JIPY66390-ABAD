# XXL-immo — plateforme de gestion immobilière

Application Django multi-agences : mandats, baux et loyers, travaux, conformité, comptabilité, documents, espace propriétaires. Chaque agence ne voit que ses propres données.

> Principe du produit : l'application **suggère, une personne décide**. Rien de ce qui est incertain n'est enregistré automatiquement, et les calculs financiers sont faits en `Decimal`, jamais en flottant.

## Ce que l'application permet

| Domaine | Fonctions |
|---|---|
| **Location** | mandats, propriétaires, locataires, baux, échéancier de loyers, règlements partiels, quittances PDF, relances d'impayés (brouillon à valider) |
| **Travaux** | dossiers, demandes de devis, ordres de service, sinistres, interventions |
| **Finance** | prêts immobiliers et échéances, comptabilité (comptes, journaux, opérations), journal des règlements de loyer, grand livre en partie double (périodes, extourne, balance) |
| **Conformité** | échéances réglementaires, dossier de preuve PDF, chaîne d'échéances |
| **Documents** | GED privée par classeur, accès tracé dans la piste d'audit |
| **Analyse** | graphe du patrimoine, recherche transversale, contrôle de la qualité des données, indicateurs de maintenance |
| **Pilotage** | tableau de bord chiffré (loyers en retard, baux à échéance, travaux en retard…) |
| **Équipe et accès** | rôles gérant / collaborateur / lecture seule, invitations, droits refusés par défaut |
| **Plateforme** | abonnements (plans, quotas, essai), journaux JSON, `/healthz/`, `/readyz/`, `/metrics/` |

Les rôles : le **gérant** crée, modifie, supprime et gère l'équipe ; le **collaborateur** crée et modifie ; la **lecture seule** consulte. L'application est servie sous `/XXL-IMMO/`.

## Démarrer en local (2 minutes)

Prérequis : Python 3.12 et [uv](https://docs.astral.sh/uv/).

```sh
uv sync
export DJANGO_DEBUG=true            # mode développement : clé secrète éphémère, SQLite
uv run python manage.py migrate
uv run python manage.py seed_demo   # comptes et données FICTIVES (voir docs/DEMO.md)
uv run python manage.py runserver   # http://127.0.0.1:8000/
```

`seed_demo` affiche une seule fois les mots de passe générés ; il ne s'exécute qu'en mode développement ou démo. Avec `DJANGO_DEMO_MODE=true`, les e-mails (liens d'invitation) s'affichent dans la console du serveur au lieu de partir.

## Déployer

Trois chemins, du plus simple au plus contrôlé. Dans tous les cas : **migrer une fois par déploiement, jamais au démarrage**, et ne rien ouvrir à l'extérieur avant la rotation des secrets (`docs/ops/ROTATION_SECRETS.md`).

### 1. Conteneur (n'importe quel hébergeur)

```sh
docker build -t abad:local .
# a) migrer (une fois, rôle propriétaire de la base)
docker run --rm -e DJANGO_SECRET_KEY=… -e DJANGO_ALLOWED_HOSTS=exemple.fr \
  -e DJANGO_DATABASE_URL="postgresql://propriétaire:…@hôte/base" abad:local python manage.py migrate --noinput
# b) lancer (rôle d'exécution, volume pour les fichiers)
docker run -d -p 8000:8000 -v abad-data:/data \
  -e DJANGO_SECRET_KEY=… -e DJANGO_ALLOWED_HOSTS=exemple.fr \
  -e DJANGO_DATABASE_URL="postgresql://exécution:…@hôte/base" \
  -e DJANGO_BEHIND_TLS_PROXY=true abad:local
```

Détails, vérifications faites et limites : `docs/ops/CONTENEUR.md` et `docs/ops/POSTGRESQL.md` (rôles de base de données).

### 2. Scalingo (hébergeur retenu pour le pilote)

Le `Procfile` lance gunicorn et exécute `migrate` après chaque construction. Stockage des fichiers : objet privé (`DJANGO_FILE_STORAGE=s3`). Pas à pas : `docs/ops/SCALINGO.md`.

### 3. Démonstration

`DJANGO_DEMO_MODE=true` ajoute un bandeau et des comptes fictifs ; **jamais en production réelle**. Voir `docs/ops/DEMO_DEPLOIEMENT.md`.

### Variables d'environnement essentielles

| Variable | Rôle |
|---|---|
| `DJANGO_SECRET_KEY` | clé secrète, 50 caractères aléatoires au moins (obligatoire hors développement) |
| `DJANGO_ALLOWED_HOSTS` | hôtes acceptés, séparés par des virgules |
| `DJANGO_DATABASE_URL` | PostgreSQL en production (sans elle : SQLite, à éviter) |
| `DJANGO_BEHIND_TLS_PROXY` | `true` seulement si un proxy de confiance termine le TLS |
| `DJANGO_HSTS_SECONDS` | durée HSTS ; commencer à 3600 |
| `DJANGO_FILE_STORAGE` | `s3` pour un stockage objet privé (`DJANGO_S3_BUCKET`, `DJANGO_S3_ENDPOINT_URL`, `DJANGO_S3_REGION`, `DJANGO_S3_ACCESS_KEY_ID`, `DJANGO_S3_SECRET_ACCESS_KEY`) |
| `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` | envoi des invitations par e-mail |
| `DJANGO_LOG_FORMAT=json` | journaux structurés, corrélés par `X-Request-ID` |
| `METRICS_TOKEN` | active `/metrics/` (fermé tant qu'il est vide) |

Aucun secret n'entre dans l'image ni dans le dépôt : tout vient de l'environnement. Copier `.env.example` comme point de départ.

### Exploitation

- **Santé** : `/healthz/` (l'application et sa base répondent), `/readyz/` (de plus, aucune migration en attente : à utiliser comme sonde de disponibilité).
- **Sauvegarde et restauration** : `docs/ops/SAUVEGARDE.md` (`scripts/backup.sh`, `scripts/restore.sh`, exercice `scripts/restore_drill.sh`).
- **Abonnements, observabilité, incidents** : `docs/ops/EXPLOITATION_SAAS.md`. **Performance** : `docs/ops/PERFORMANCE.md`.
- **Premier gérant d'une agence** : `docs/ops/PREMIER_GERANT.md`.

## Développer

```sh
export DJANGO_DEBUG=true
uv run python manage.py test        # suite complète (SQLite)
bash scripts/ci.sh                  # porte de qualité : lint, tests, migrations, couverture (seuil 94 %)
```

Règles du dépôt : tests écrits d'abord, aucun secret dans le code, isolation entre agences vérifiée par des tests, montants en `Decimal`. `requirements.txt` se régénère avec `uv export --no-hashes --no-dev --no-emit-project -o requirements.txt`.

## Documentation

| Pour… | Lire |
|---|---|
| comprendre l'architecture | `docs/architecture/` (modèle de domaine, sécurité, événements, graphe, moteur financier) |
| voir l'état et les décisions | `docs/IMPLEMENTATION_STATUS.md`, `docs/DECISION_LOG.md` |
| connaître ce qui reste à valider | `docs/DETTES_TECHNIQUES.md` |
| la sécurité et les droits | `docs/SECURITY_AUDIT.md`, `docs/ops/TABLEAU_DROITS_CODE.md` |
| la stratégie de test | `docs/QA_STRATEGY.md` |

Les dépôts `xxl-lockimmo` (Vue) et `xxl-lockimmo-backend` (FastAPI) sont gelés : cette base Django est la base unique retenue.
