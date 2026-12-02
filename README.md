# XXL-immo — la gestion immobilière où l'application suggère et la personne décide

Plateforme Django **multi-agences** pour gérer mandats, baux, loyers, travaux, conformité, comptabilité et documents. Chaque agence ne voit que ses données ; chaque chiffre affiché se retrace ; rien d'incertain n'est enregistré sans validation humaine.

<p align="center">
  <img src="docs/images/tableau-de-bord.png" alt="Tableau de bord : indicateurs chiffrés, actions requises, à préparer" width="860">
  <br><sub>Le tableau de bord : neuf indicateurs réellement calculés (montants exacts), chacun mène à l'écran où agir.</sub>
</p>

> Les captures viennent de la **plateforme de démonstration** : toutes les données sont fictives (bandeau jaune visible).

## En un coup d'œil

| | |
|---|---|
| **Multi-agences sûr** | une agence ne voit jamais les données d'une autre ; droits refusés par défaut, vérifiés côté serveur |
| **Argent exact** | tout en `Decimal`, jamais de flottant ; règlements journalisés, rejouables sans doublon |
| **Rien de caché** | historique immuable, piste d'audit, chaque chiffre mène à ses lignes sources |
| **Humain aux commandes** | l'application propose, un gérant valide ; aucune prédiction inventée quand les données manquent |
| **Prêt à exploiter** | santé, métriques, journaux JSON, abonnements et quotas, sauvegarde et restauration |

## Les écrans principaux

<table>
<tr>
<td width="50%"><img src="docs/images/echeancier-loyers.png" alt="Échéancier des loyers d'un bail"><br><b>Loyers d'un bail</b> — dû, réglé, reste à payer, statut de chaque mois, quittance PDF.</td>
<td width="50%"><img src="docs/images/regler-un-loyer.png" alt="Enregistrement d'un règlement"><br><b>Enregistrer un règlement</b> — partiel autorisé, trop-perçu refusé, un double clic ne règle qu'une fois.</td>
</tr>
<tr>
<td><img src="docs/images/relances-impayes.png" alt="Relances des loyers impayés"><br><b>Relances d'impayés</b> — brouillons à relire et valider ; l'envoi n'est jamais automatique.</td>
<td><img src="docs/images/qualite-des-donnees.png" alt="Contrôle de la qualité des données"><br><b>Qualité des données</b> — anomalies classées par gravité, en lecture seule, avec le lien vers la fiche à corriger.</td>
</tr>
<tr>
<td><img src="docs/images/conformite.png" alt="Échéances de conformité"><br><b>Conformité</b> — échéances réglementaires, dossier de preuve PDF, chaîne d'échéances.</td>
<td><img src="docs/images/finance-prets.png" alt="Prêts immobiliers et échéances"><br><b>Prêts</b> — capital, intérêts, assurance et capital restant, en décimal exact.</td>
</tr>
<tr>
<td><img src="docs/images/equipe.png" alt="Gestion de l'équipe et des rôles"><br><b>Équipe</b> — invitations, rôles (gérant, collaborateur, lecture seule), désactivation d'un accès.</td>
<td><img src="docs/images/connexion.png" alt="Page de connexion"><br><b>Connexion</b> — par e-mail ; essai et abonnements gérés par la plateforme.</td>
</tr>
</table>

## Fonctions principales

| Domaine | Ce que l'on peut faire |
|---|---|
| **Location** | mandats, propriétaires, locataires, baux, échéancier généré, règlements partiels, quittances PDF, relances d'impayés |
| **Travaux** | dossiers, demandes de devis, ordres de service, sinistres, interventions |
| **Finance** | prêts et échéances, comptabilité (comptes, journaux, opérations), **journal des règlements**, **grand livre en partie double** |
| **Conformité** | échéances réglementaires, dossier de preuve, chaîne d'échéances |
| **Documents** | GED privée par classeur ; chaque accès est tracé |
| **Analyse** | graphe du patrimoine, recherche transversale, qualité des données, indicateurs de maintenance |
| **Équipe** | rôles, invitations, désactivation ; le gérant seul supprime et gère l'équipe |
| **Plateforme** | abonnements (plans, quotas, essai), `/healthz/`, `/readyz/`, `/metrics/`, journaux structurés |

## Améliorations et innovations apportées

**Fiabilité de l'argent**
- *Journal des règlements immuable* : un règlement ne se modifie ni ne se supprime, il s'annule par un mouvement inverse, une seule fois. Le cumul de l'échéance est rapproché du journal ; le solde antérieur est signalé « antérieur », jamais reconstitué.
- *Idempotence* : une clé unique par règlement rend le double envoi inoffensif. Un rejeu avec un autre montant est refusé, pas avalé.
- *Grand livre en partie double* : écritures équilibrées à l'euro près, périodes ouvertes puis clôturées par le gérant, correction par **extourne liée**, balance dont chaque chiffre se retrace jusqu'à ses lignes. Aucune conformité comptable n'est affirmée : le plan comptable reste à valider.

**Sécurité et confiance**
- *Droits refusés par défaut*, rôles du catalogue, isolation entre agences prouvée par des tests sur chaque référence ; actions sensibles réservées au gérant.
- *Moteur d'autonomie borné par le risque* : trois niveaux d'autonomie ; une tâche à risque élevé ne dépasse jamais « semi-automatique » ; une suggestion n'est jamais exécutée par le système.
- *Graphe immobilier honnête* : une relation « confirmée » est un lien réellement stocké ; une relation « suggérée » est distinguée et jamais présentée comme un fait.
- *Aucun score inventé* : statistiques avec un échantillon minimal explicite, « non évaluable » quand les données manquent.

**Fiabilité d'exploitation**
- *Événements fiables* : file d'événements métier, une livraison par abonné, au moins une fois, avec reprise des tâches bloquées.
- *Pannes de base de données éprouvées* par fautes injectées : message clair, erreur journalisée, aucune donnée à moitié écrite.
- *Santé et métriques* : `/readyz/` refuse le trafic tant qu'une migration manque ; `/metrics/` est fermé sans jeton ; journaux JSON corrélés par identifiant de requête, sans secret.

**Performance mesurée, pas supposée**

| Écran | Requêtes SQL à 40 lignes, avant → après |
|---|---|
| Opérations comptables | 91 → 5 |
| Comptes comptables | 91 → 5 |
| Classeurs de documents | 50 → 7 |
| Toute page (périmètre d'agence) | 15–18 recherches identiques → 0 |

Chaque correction est gardée par un test de non-régression (nombre de requêtes indépendant du volume). Rapport : `docs/ops/PERFORMANCE.md`.

**Expérience**
- Navigation par activités (six groupes et une barre secondaire) au lieu de quatorze liens plats ; recherche globale ; système de design *Serenity* avec contrastes AA vérifiés par test.

**Qualité de fabrication**
- 2 056 tests, 97 % de couverture (seuil 94 %), lint de sécurité, contrôle des migrations ; une porte unique : `bash scripts/ci.sh`.
- Une revue indépendante a été menée sur le code ajouté : aucun problème critique ; les constats sont traités ou consignés (`docs/ops/REVUE_INDEPENDANTE.md`).

> Ce qui reste à décider ou valider est listé, sans détour, dans `docs/DETTES_TECHNIQUES.md`.

## Démarrer en local (2 minutes)

Prérequis : Python 3.12 et [uv](https://docs.astral.sh/uv/).

```sh
uv sync
export DJANGO_DEBUG=true            # mode développement : clé secrète éphémère, SQLite
uv run python manage.py migrate
uv run python manage.py seed_demo   # comptes et données FICTIVES (voir docs/DEMO.md)
uv run python manage.py runserver   # http://127.0.0.1:8000/XXL-IMMO
```

`seed_demo` affiche une seule fois les mots de passe générés ; il ne s'exécute qu'en mode développement ou démo. Avec `DJANGO_DEMO_MODE=true`, les e-mails (liens d'invitation) s'affichent dans la console du serveur au lieu de partir.

## Déployer

Quatre chemins. Dans tous les cas : **migrer une fois par déploiement, jamais au démarrage**, et ne rien ouvrir à l'extérieur avant la rotation des secrets (`docs/ops/ROTATION_SECRETS.md`).

### 0. Serveur local (votre machine, sans domaine)

```sh
colima start                          # ou tout moteur Docker déjà lancé
sh scripts/local.sh up                # démonstration (données fictives) ; --sans-demo pour une base vide
# → https://localhost:8443/XXL-IMMO     (certificat interne : voir docs/ops/DEPLOIEMENT_LOCAL.md)
sh scripts/local.sh sauvegarde        # copie de la base dans ~/abad-sauvegardes
```

Application + PostgreSQL 16 + proxy HTTPS ; secrets générés au hasard (jamais dans le dépôt) ; un seul port publié, sur `127.0.0.1`. Vérifié : santé, connexion, métriques protégées, sauvegarde puis restauration. Détails et limites : `docs/ops/DEPLOIEMENT_LOCAL.md`.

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

Le `Procfile` lance gunicorn et exécute `migrate` après chaque construction. Fichiers : stockage objet privé (`DJANGO_FILE_STORAGE=s3`). Pas à pas : `docs/ops/SCALINGO.md`.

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

Aucun secret n'entre dans l'image ni dans le dépôt : tout vient de l'environnement. `.env.example` liste les variables, sans valeur.

### Exploitation

- **Santé** : `/healthz/` (l'application et sa base répondent) ; `/readyz/` (de plus, aucune migration en attente : sonde de disponibilité).
- **Sauvegarde et restauration** : `docs/ops/SAUVEGARDE.md` (`scripts/backup.sh`, `scripts/restore.sh`, exercice `scripts/restore_drill.sh`).
- **Abonnements, observabilité, incidents** : `docs/ops/EXPLOITATION_SAAS.md`.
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
| comprendre l'architecture | `docs/architecture/` (domaine, sécurité, événements, graphe, moteur financier) |
| voir l'état et les décisions | `docs/IMPLEMENTATION_STATUS.md`, `docs/DECISION_LOG.md` |
| connaître ce qui reste à valider | `docs/DETTES_TECHNIQUES.md` |
| la sécurité et les droits | `docs/SECURITY_AUDIT.md`, `docs/ops/TABLEAU_DROITS_CODE.md` |
| la performance | `docs/ops/PERFORMANCE.md` |
| la stratégie de test | `docs/QA_STRATEGY.md` |

Les dépôts `xxl-lockimmo` (Vue) et `xxl-lockimmo-backend` (FastAPI) sont gelés : cette base Django est la base unique retenue.
