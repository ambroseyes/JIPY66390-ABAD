# XXL-immo — la gestion immobilière où l'application suggère et la personne décide

Plateforme Django **multi-agences** pour gérer mandats, baux, loyers, travaux, conformité, comptabilité et documents. Chaque agence ne voit que ses données ; chaque chiffre affiché se retrace ; rien d'incertain n'est enregistré sans validation humaine.

<p align="center">
  <img src="docs/images/tableau-de-bord.png" alt="Tableau de bord : barre latérale à icônes, actions requises, boutons d'action" width="860">
  <br><sub>Le tableau de bord : ce qui demande votre attention aujourd'hui, chaque alerte mène à l'écran où agir.</sub>
</p>

> Toutes les captures viennent de la **plateforme de démonstration** : données entièrement fictives (bandeau jaune visible), domaine réservé `demo.example`. Elles sont reproductibles : `seed_demo` puis `runserver` (voir « Démarrer en local »).

## Sommaire

[La nouvelle interface](#la-nouvelle-interface) · [Les écrans principaux](#les-écrans-principaux) · [Fonctions principales](#fonctions-principales) · [Sécurité](#sécurité) · [Démarrer en local](#démarrer-en-local-2-minutes) · [Déployer](#déployer) · [Développer](#développer) · [Documentation](#documentation)

## En un coup d'œil

| | |
|---|---|
| **Multi-agences sûr** | une agence ne voit jamais les données d'une autre ; droits refusés par défaut, vérifiés côté serveur |
| **Argent exact** | tout en `Decimal`, jamais de flottant ; règlements journalisés, rejouables sans doublon |
| **Rien de caché** | historique immuable, piste d'audit, chaque chiffre mène à ses lignes sources |
| **Humain aux commandes** | l'application propose, un gérant valide ; aucune prédiction inventée quand les données manquent |
| **Prêt à exploiter** | santé, métriques, journaux JSON, abonnements et quotas, sauvegarde et restauration |

## La nouvelle interface

Le système de design *Serenity* (V2 Premium) repose sur trois éléments, visibles sur chaque écran.

**Une barre latérale à icônes.** Le tableau de bord, cinq groupes d'activités (Location, Travaux, Finance, Conformité et documents, Analyse) puis « Compte et aide », au lieu de quatorze liens plats ; le groupe courant se déplie en sous-menu, avec la collection d'icônes *Facades 2.0* (une icône par entrée). La barre se replie, et devient un panneau coulissant sur petit écran.

**Deux niveaux de boutons, pour que l'action principale ne se noie jamais.**
- le bouton **plein vert** est l'action principale de l'écran (« Voir les mandats », « Enregistrer le règlement ») ;
- le bouton **contour** est l'action secondaire (« Annuler », « Ajouter les mois manquants », avec son icône « + ») ;
- les actions de ligne sont des liens à icône : télécharger la quittance, modifier, supprimer ou annuler un règlement (en rouge, jamais en vert).

**Des états lisibles sans la couleur seule.** Pastilles de statut (« Réglé », « En retard ») avec libellé, messages d'erreur résumés en tête de formulaire, champs obligatoires annoncés dans le libellé, contrastes AA vérifiés par test.

<table>
<tr>
<td width="50%"><img src="docs/images/formulaire-mandat.png" alt="Formulaire de mandat en sections"><br><b>Formulaires</b> — sections titrées, aide sous chaque champ, « obligatoire » annoncé dans le libellé, lien « + Ajouter » à côté de la liste, fil d'Ariane.</td>
<td width="50%"><img src="docs/images/biens.png" alt="Liste des biens"><br><b>Listes</b> — recherche globale toujours visible en haut, fil d'Ariane, actions de ligne à icône.</td>
</tr>
<tr>
<td><img src="docs/images/mode-sombre.png" alt="Tableau de bord en thème sombre"><br><b>Thème clair, sombre ou système</b> — choisi dans la barre latérale ; mêmes contrastes vérifiés.</td>
<td align="center"><img src="docs/images/mobile-accueil.png" alt="Tableau de bord sur téléphone" width="220"> <img src="docs/images/mobile-baux.png" alt="Liste des baux sur téléphone" width="220"><br><b>Sur téléphone</b> — menu coulissant, boutons pleine largeur.</td>
</tr>
</table>

## Les écrans principaux

<table>
<tr>
<td width="50%"><img src="docs/images/baux.png" alt="Liste des baux"><br><b>Baux</b> — locataire, bien, loyer, statut ; accès direct aux loyers et aux quittances.</td>
<td width="50%"><img src="docs/images/echeancier-loyers.png" alt="Échéancier des loyers d'un bail"><br><b>Loyers d'un bail</b> — dû, réglé, reste à payer, statut de chaque mois, quittance PDF.</td>
</tr>
<tr>
<td><img src="docs/images/regler-un-loyer.png" alt="Enregistrement d'un règlement"><br><b>Enregistrer un règlement</b> — partiel autorisé, trop-perçu refusé, un double clic ne règle qu'une fois.</td>
<td><img src="docs/images/relances-impayes.png" alt="Relances des loyers impayés"><br><b>Relances d'impayés</b> — brouillons à relire et valider ; l'envoi n'est jamais automatique.</td>
</tr>
<tr>
<td><img src="docs/images/tresorerie.png" alt="Trésorerie prévisionnelle"><br><b>Trésorerie prévisionnelle</b> — encaissements attendus, calculés à partir des échéances réelles.</td>
<td><img src="docs/images/finance-prets.png" alt="Prêts immobiliers"><br><b>Prêts</b> — capital, intérêts, assurance et capital restant, en décimal exact.</td>
</tr>
<tr>
<td><img src="docs/images/echeances-du-pret.png" alt="Échéances d'un prêt"><br><b>Échéances d'un prêt</b> — réglées, en retard, à venir.</td>
<td><img src="docs/images/conformite.png" alt="Échéances de conformité"><br><b>Conformité</b> — échéances réglementaires, dossier de preuve PDF, chaîne d'échéances.</td>
</tr>
<tr>
<td><img src="docs/images/travaux.png" alt="Dossiers de travaux"><br><b>Travaux</b> — dossiers, devis, ordres de service, interventions.</td>
<td><img src="docs/images/qualite-des-donnees.png" alt="Contrôle de la qualité des données"><br><b>Qualité des données</b> — anomalies classées par gravité, en lecture seule, avec le lien vers la fiche à corriger.</td>
</tr>
<tr>
<td><img src="docs/images/recherche.png" alt="Recherche transversale"><br><b>Recherche</b> — transversale, avec des recherches ciblées sur le patrimoine.</td>
<td><img src="docs/images/equipe.png" alt="Gestion de l'équipe et des rôles"><br><b>Équipe</b> — invitations, rôles (gérant, collaborateur, lecture seule), désactivation d'un accès.</td>
</tr>
<tr>
<td colspan="2" align="center"><img src="docs/images/connexion.png" alt="Page de connexion" width="640"><br><b>Connexion</b> — par e-mail ; essai et abonnements gérés par la plateforme.</td>
</tr>
</table>

## Fonctions principales

| Domaine | Ce que l'on peut faire |
|---|---|
| **Location** | mandats, propriétaires, locataires, biens, baux, échéancier généré, règlements partiels, quittances PDF, relances d'impayés, trésorerie prévisionnelle |
| **Travaux** | dossiers, demandes de devis, ordres de service, sinistres, interventions |
| **Finance** | prêts et échéances, comptabilité (comptes, journaux, opérations), **journal des règlements**, **grand livre en partie double**, rapprochement, simulation de portefeuille |
| **Conformité** | échéances réglementaires, dossier de preuve, chaîne d'échéances |
| **Documents** | GED privée par classeur ; chaque accès est tracé ; fichiers contrôlés à l'envoi |
| **Analyse** | graphe du patrimoine, recherche transversale, qualité des données, indicateurs de maintenance |
| **Équipe** | rôles, invitations, désactivation ; le gérant seul supprime et gère l'équipe |
| **Plateforme** | abonnements (plans, quotas, essai), `/healthz/`, `/readyz/`, `/metrics/`, journaux structurés |

## Sécurité

Le programme « Secure by Design » durcit l'application domaine par domaine ; le détail, les preuves et **ce qui n'est pas prouvé** sont dans [`XXL-Lockimmo_Security/`](XXL-Lockimmo_Security/) (un rapport par domaine, matrices de traçabilité, procédures). Aucune invulnérabilité ni conformité complète n'est affirmée.

| Domaine | Mesures en place | Rapport |
|---|---|---|
| **Administration** | second facteur TOTP obligatoire pour l'accès à `/admin/` hors développement, ré-authentification avant les actions destructrices, administration refusée par défaut, garde contre l'auto-élévation de privilèges, journal d'audit en ajout seul | `17_ADMIN_SECURITY.md`, `23_SECURITY_LOGGING.md` |
| **Comptes et sessions** | lien de réinitialisation à usage unique (30 min), inactivité et durée absolue de session bornées, réponses identiques que le compte existe ou non | `04_AUTHENTICATION.md`, `14_SESSION_SECURITY.md`, `15_PASSWORD_RESET.md` |
| **Secrets et démarrage** | la production refuse de démarrer sans clé secrète, hôtes et base explicites ; scanner de secrets dans la CI et en pré-commit | `06_SECRETS_MANAGEMENT.md`, `21_GIT_SECRETS_AUDIT.md` |
| **Finance** | webhook de paiement signé (HMAC) avec fenêtre anti-rejeu, montants et devises relus en base, contraintes de positivité | `18_FINANCIAL_SECURITY.md` |
| **Fichiers** | type réel vérifié, contenu actif refusé, mise en quarantaine, analyse antivirus **en échec fermé** (si le moteur ne répond pas, le fichier reste « en attente » et non téléchargeable ; aucun moteur n'est fourni : à brancher avant la production) | `16_FILE_SECURITY.md` |
| **Isolation des données** | filtres par agence prouvés par balayage de routes ; *Row-Level Security* PostgreSQL préparée, **désactivée par défaut** | `07_ACCESS_CONTROL.md`, `08_DATA_ISOLATION_RLS.md` |
| **Entrées** | échappement des gabarits, requêtes paramétrées, CSRF, redirections validées ; CSP encore en mode rapport | `10_INPUT_VALIDATION.md`, `11_XSS_SQL_INJECTION.md`, `13_CSRF_PROTECTION.md` |

Points ouverts connus (décisions du propriétaire, pas des promesses) : rotation de la clé Django et du mot de passe SMTP exposés dans l'historique Git, politique d'enrôlement du second facteur, HSTS à activer par paliers, installation d'un moteur antivirus. Voir `XXL-Lockimmo_Security/27_PRODUCTION_CHECKLIST.md`.

## Améliorations et innovations apportées

**Fiabilité de l'argent**
- *Journal des règlements immuable* : un règlement ne se modifie ni ne se supprime, il s'annule par un mouvement inverse, une seule fois. Le cumul de l'échéance est rapproché du journal ; le solde antérieur est signalé « antérieur », jamais reconstitué.
- *Idempotence* : une clé unique par règlement rend le double envoi inoffensif. Un rejeu avec un autre montant est refusé, pas avalé.
- *Grand livre en partie double* : écritures équilibrées à l'euro près, périodes ouvertes puis clôturées par le gérant, correction par **extourne liée**, balance dont chaque chiffre se retrace jusqu'à ses lignes. Aucune conformité comptable n'est affirmée : le plan comptable reste à valider.

**Confiance**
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

**Qualité de fabrication**
- Taille mesurée du code (générée, comparée à la réalité par un test) : 19 applications, 102 modèles, 230 routes hors administration, 192 gabarits, 249 fichiers de test, 120 migrations. Source : `docs/conception_v2/CHIFFRES_MESURES.md`.
- Une porte unique : `bash scripts/ci.sh` (lint, tests, migrations, couverture avec seuil de 94 %), plus un contrôle de sécurité `scripts/ci_securite.sh`. Les tests passent en ordre aléatoire (`docs/ops/ORDRE_ALEATOIRE.md`).
- Ce qui reste à décider ou valider est listé, sans détour, dans `docs/DETTES_TECHNIQUES.md`.

## Démarrer en local (2 minutes)

Prérequis : Python 3.12 et [uv](https://docs.astral.sh/uv/).

```sh
uv sync
export DJANGO_DEBUG=true            # mode développement : clé secrète éphémère, SQLite
uv run python manage.py migrate
uv run python manage.py seed_demo   # comptes et données FICTIVES (voir docs/DEMO.md)
uv run python manage.py runserver   # http://127.0.0.1:8000/XXL-IMMO
```

`seed_demo` affiche une seule fois les mots de passe générés ; il ne s'exécute qu'en mode développement ou démo. Avec `DJANGO_DEMO_MODE=true`, le bandeau jaune s'affiche et les e-mails (liens d'invitation) apparaissent dans la console du serveur au lieu de partir.

## Déployer

Quatre chemins. Dans tous les cas : **migrer une fois par déploiement, jamais au démarrage**, et ne rien ouvrir à l'extérieur avant la rotation des secrets (`docs/ops/ROTATION_SECRETS.md`).

### 0. Serveur local (votre machine, sans domaine)

```sh
colima start                          # ou tout moteur Docker déjà lancé
sh scripts/local.sh up                # démonstration (données fictives) ; --sans-demo pour une base vide
# → https://localhost:8443/XXL-IMMO     (certificat interne : voir docs/ops/DEPLOIEMENT_LOCAL.md)
sh scripts/local.sh sauvegarde        # copie de la base dans ~/abad-sauvegardes
```

Application + PostgreSQL 16 + proxy HTTPS ; secrets générés au hasard (jamais dans le dépôt) ; un seul port publié, sur `127.0.0.1`. Détails et limites : `docs/ops/DEPLOIEMENT_LOCAL.md`.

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
| `DJANGO_ALLOWED_HOSTS` | hôtes acceptés, séparés par des virgules ; refusés : vide, `*`, schéma, port |
| `DJANGO_DATABASE_URL` | PostgreSQL en production (sans elle, la production refuse de démarrer sauf choix explicite `DJANGO_SQLITE_PATH`) |
| `DJANGO_DOMAINE_PUBLIC` | domaine de confiance des liens envoyés par e-mail |
| `DJANGO_BEHIND_TLS_PROXY` | `true` seulement si un proxy de confiance termine le TLS |
| `DJANGO_HSTS_SECONDS` | durée HSTS ; commencer à 3600, `DJANGO_HSTS_PRELOAD` exige 31536000 et les sous-domaines |
| `DJANGO_MFA_ADMIN_OBLIGATOIRE`, `DJANGO_ADMIN_REAUTH_OBLIGATOIRE` | second facteur et ré-authentification de l'administration (obligatoires hors développement : les désactiver arrête le démarrage) |
| `DJANGO_SESSION_INACTIVITE_SECONDES`, `DJANGO_SESSION_DUREE_ABSOLUE_SECONDES` | bornes de session |
| `DJANGO_ANTIVIRUS`, `DJANGO_CLAMD_HOST`/`PORT`/`SOCKET` | moteur d'analyse des fichiers déposés (échec fermé : voir `XXL-Lockimmo_Security/16_FILE_SECURITY.md`) |
| `DJANGO_ABONNEMENTS_WEBHOOK_SECRET` | signature du webhook de paiement (vide : toute notification refusée) |
| `DJANGO_RLS_ENABLED` | isolation PostgreSQL par ligne (désactivée par défaut ; procédure dans `XXL-Lockimmo_Security/08_DATA_ISOLATION_RLS.md`) |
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
- **Mise en production sécurisée** : `XXL-Lockimmo_Security/27_PRODUCTION_CHECKLIST.md`.

## Développer

```sh
export DJANGO_DEBUG=true
uv run python manage.py test        # suite complète (SQLite)
bash scripts/ci.sh                  # porte de qualité : lint, tests, migrations, couverture (seuil 94 %)
```

Règles du dépôt : tests écrits d'abord, aucun secret dans le code (valeurs de test générées à l'exécution), isolation entre agences vérifiée par des tests, montants en `Decimal`. `requirements.txt` se régénère avec `uv export --no-hashes --no-dev --no-emit-project -o requirements.txt`.

## Documentation

| Pour… | Lire |
|---|---|
| comprendre l'architecture | `docs/architecture/` (domaine, sécurité, événements, graphe, moteur financier) |
| voir l'état et les décisions | `docs/IMPLEMENTATION_STATUS.md`, `docs/DECISION_LOG.md` |
| connaître ce qui reste à valider | `docs/DETTES_TECHNIQUES.md` |
| la sécurité et les droits | `XXL-Lockimmo_Security/`, `docs/SECURITY_AUDIT.md`, `docs/ops/TABLEAU_DROITS_CODE.md` |
| la performance | `docs/ops/PERFORMANCE.md` |
| la stratégie de test | `docs/QA_STRATEGY.md` |
| l'interface (design, icônes, composants) | `XXL-LOCKIMMO_UI_Premium_V2/` (kit et aperçus) |

Les dépôts `xxl-lockimmo` (Vue) et `xxl-lockimmo-backend` (FastAPI) sont gelés : cette base Django est la base unique retenue.
