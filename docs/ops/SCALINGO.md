# Déployer le pilote sur Scalingo (D4)

**Statut : code prêt et testé en local ; rien n'est déployé, aucun compte n'est créé.** Hébergeur choisi le 2026-11-26
(`docs/DECISION_LOG.md`). Ne rien ouvrir à l'extérieur avant la rotation des secrets (`ROTATION_SECRETS.md`) et la levée du
tableau des droits (`TABLEAU_DROITS_CODE.md`). Documentation Scalingo lue le 2026-11-26 : démarrage Django, langage Python,
connexion PostgreSQL, variables d'environnement (doc.scalingo.com).

## 1. Ce que le dépôt fournit

| Fichier | Rôle |
|---|---|
| `Procfile` | `web` : gunicorn sur le port `$PORT` donné par la plateforme ; `postdeploy` : `migrate --noinput`, lancé dans un conteneur à part après la construction, avant de remplacer l'ancienne version |
| `.python-version` | Python **3.12**, la même version que l'image de conteneur (par défaut, Scalingo prendrait 3.15) |
| `requirements.txt` | dépendances épinglées, dont `django-storages` et `boto3` pour le stockage objet |
| `src/stockage.py` | choix du stockage des fichiers par l'environnement : disque local (défaut) ou S3 |
| `src/dburl.py` | l'URL de base de Scalingo finit par `?sslmode=prefer` (TLS facultatif) : en production, elle est relevée à `require` |

Les fichiers statiques sont collectés par la plateforme pendant la construction (`collectstatic`) et servis par WhiteNoise. Le nombre de
processus gunicorn suit la taille du conteneur (`WEB_CONCURRENCY`, fixé par Scalingo : 2 pour un conteneur M).

## 2. Pourquoi un stockage objet

Le disque d'un conteneur Scalingo est **éphémère** : un fichier téléversé y disparaîtrait au prochain déploiement ou redémarrage. Avec
`DJANGO_FILE_STORAGE=s3`, les fichiers vont dans **un compartiment privé** :

- `prive/` : documents de la GED. **Aucun lien** (`.url` refusé) ; ils ne sortent que par la vue de téléchargement, qui vérifie le
  compte et inscrit l'accès dans la piste d'audit.
- `media/` : autres fichiers téléversés (logos, photos de sinistres). Lisibles par **lien signé valable 5 minutes** ; jamais publics.
- Aucun fichier n'est jamais écrasé (`file_overwrite` désactivé) ; tout objet est créé en lecture privée.

## 3. Mise en place (par vous, le moment venu)

1. **Compte et application** Scalingo, région à choisir (`osc-fr1` standard, ou `osc-secnum-fr1`) ; ajouter l'extension PostgreSQL
   (Starter 512M pour un pilote).
2. **Compartiment S3 européen** (par exemple Scaleway, Paris), **privé**, avec une clé d'accès limitée à ce seul compartiment.
   Activer le **versionnage** des objets (protection contre une suppression ou un écrasement accidentels).
3. **Variables d'environnement** (tableau de bord, onglet Environment ; jamais dans un fichier suivi par Git) :

| Variable | Valeur |
|---|---|
| `DJANGO_SECRET_KEY` | clé **neuve**, propre à cet environnement (`python -c "import secrets; print(secrets.token_urlsafe(60))"`) |
| `DJANGO_DEBUG` | `false` |
| `DJANGO_ALLOWED_HOSTS` | `nom-app.osc-fr1.scalingo.io` (et votre domaine) |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | `https://nom-app.osc-fr1.scalingo.io` (et votre domaine) |
| `DJANGO_BEHIND_TLS_PROXY` | `true` : le routeur Scalingo termine le TLS ; l'application n'est joignable que par lui |
| `DJANGO_DATABASE_URL` | `$SCALINGO_POSTGRESQL_URL` : un **alias**, pas une copie de la valeur (la valeur peut changer lors d'une maintenance) |
| `DJANGO_FILE_STORAGE` | `s3` |
| `DJANGO_S3_BUCKET`, `DJANGO_S3_REGION` | nom et région du compartiment (par exemple `fr-par`) |
| `DJANGO_S3_ENDPOINT_URL` | adresse **https** du service (par exemple `https://s3.fr-par.scw.cloud`) |
| `DJANGO_S3_ACCESS_KEY_ID`, `DJANGO_S3_SECRET_ACCESS_KEY` | clé du compartiment |
| `DJANGO_EMAIL_BACKEND`, `DJANGO_EMAIL_HOST`, `DJANGO_EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DJANGO_DEFAULT_FROM_EMAIL` | service d'envoi transactionnel retenu (proposé : Scaleway, `smtp.tem.scaleway.com`) ; sans eux, les e-mails restent **non envoyés** |
| `DJANGO_RENT_REMINDER_EMAIL` | `false` tant que SEC-04 n'est pas fermé |
| `DJANGO_PROPOSER_RELANCES` | `false` : propositions automatiques de relances en brouillon (Phase 7, aucun envoi) ; aucun planificateur n'est installé |

   Chaque variable manquante ou invalide **arrête le démarrage** avec son nom, jamais sa valeur.
4. **Activer « Force TLS connections »** sur la base (tableau de bord de la base, Settings, Internet Access).
5. **Déployer** : `git push` vers le dépôt Scalingo de l'application (adresse donnée par `scalingo --app nom-app git-show`). Les
   migrations passent par l'étape `postdeploy`.
6. **Premier gérant** : `scalingo --app nom-app run python manage.py creer_gerant …` (voir `docs/ops/PREMIER_GERANT.md`).
7. **Contrôler** : `https://nom-app.osc-fr1.scalingo.io/healthz/` répond `ok` ; envoi puis téléchargement d'un document fictif ; la
   console du compartiment montre l'objet sous `prive/`, en lecture privée.

## 4. Vérifié, et non vérifié

**Vérifié en local** (`tests/test_scalingo.py`, 22 tests ; S3 simulé par moto, en mémoire ; les tests passent aussi avec tout accès
réseau coupé) : `Procfile` et version de Python ; dépendances épinglées, simulateur absent de la production ; choix du stockage, variables
manquantes nommées sans valeur, adresse non chiffrée refusée ; envoi, téléchargement par le seul propriétaire, refus d'un autre compte,
suppression de l'objet avec le document, objet disparu donnant une 404 propre, aucun droit de lecture publique sur l'objet ; `prefer`
relevé à `require`, `disable` respecté ; serveur d'e-mail choisi par l'environnement, valeurs par défaut inchangées. **Six sabotages
volontaires** (lien public, lecture publique, `prefer` conservé, préfixes confondus, S3 ignoré, adresse http acceptée) : tous détectés.
CI locale : analyse statique, contrôles, migrations depuis une base vide et `check --deploy` sans avertissement : réussis.

**Non vérifié** : aucun déploiement réel ; comportement du vrai service S3 (Scaleway) et de la vraie base Scalingo ; disponibilité de
PostgreSQL 16 chez Scalingo ; suite complète sur PostgreSQL pour cet incrément (aucun démon Docker disponible) ; durée de la
construction et de `collectstatic` sur la plateforme.

## 5. Limites connues (à décider)

- **Un seul utilisateur de base.** Scalingo fournit un utilisateur propriétaire : la séparation entre rôle propriétaire et rôle
  d'exécution (`scripts/postgresql_roles.sql`) **ne s'applique pas** telle quelle. Les déclencheurs de la piste d'audit (`audit/0004`)
  refusent toujours modification et effacement, mais un propriétaire peut les désactiver. À revoir si la plateforme permet un second
  utilisateur aux droits réduits.
- **Sauvegarde des fichiers.** `scripts/backup.sh` sauvegarde la base et un dossier local, **pas le compartiment S3**. Pour le pilote :
  versionnage des objets activé (étape 2) et sauvegardes de la base de Scalingo (quotidiennes, restauration à un instant précis). Une
  copie chiffrée hors site de la base et des fichiers reste à décider (D11, D12).
- **Fichiers déjà sur disque.** Aucun transfert du disque vers S3 n'est prévu : inutile pour un premier déploiement (base neuve).
- **Liens signés.** Un lien vers un logo ou une photo reste utilisable par quiconque le reçoit pendant 5 minutes.
