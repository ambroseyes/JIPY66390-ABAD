# Déployer la démo publique (demo.exemple.com)

Objectif : une plateforme **complète**, avec des **données fictives**, sur laquelle **toute personne** peut essayer les fonctionnalités. Le kit est prêt ; **rien n'est déployé** et rien ne doit l'être avant les conditions ci-dessous.

## Conditions préalables (aucune n'est levée par ce document)

| Condition | État | Pourquoi |
|---|---|---|
| Rotation des secrets (SEC-04) | **OUVERT** (`ROTATION_SECRETS.md`) | l'ancien mot de passe de messagerie et l'ancienne clé Django sont dans l'historique ; une démo ouverte multiplie les copies du dépôt, des journaux et des sauvegardes |
| Hébergeur (D4) | **à choisir** | le kit suppose une machine Linux avec Docker et un nom de domaine ; aucun fournisseur n'est imposé |
| Droits sur le code | à clarifier | avant tout partage hors de l'équipe |
| Nouvelle clé Django propre à la démo | à générer | **jamais** celle d'un autre environnement |

## Ce que contient le kit (`deploy/demo/`)

| Fichier | Rôle |
|---|---|
| `docker-compose.yml` | quatre services : `db` (PostgreSQL 16), `app` (gunicorn), `init` (une fois : migrations, rôle d'exécution, données fictives), `proxy` (Caddy, HTTPS) |
| `Caddyfile` | certificat HTTPS obtenu et renouvelé seul pour `DEMO_DOMAIN` ; transmet à `app:8000` |
| `env.example` | modèle de configuration : **repères à remplacer, jamais de vraie valeur** |
| `scripts/demo_init.sh`, `scripts/demo_roles.py` | initialisation relançable sans effet ; droits du rôle d'exécution lus dans `scripts/postgresql_roles.sql` (une seule source) |

**Exposition :** seul le proxy publie des ports (80 et 443). La base et l'application n'en publient aucun (testé). L'application fait confiance à l'en-tête `X-Forwarded-Proto` **parce que** seul le proxy peut l'atteindre.

## Étapes (le moment venu)

1. **DNS :** un enregistrement A/AAAA de `demo.exemple.com` vers la machine (remplacer par votre vrai nom).
2. **Machine :** Docker et le plugin Compose ; ports 80 et 443 ouverts.
3. **Configuration :** `cp deploy/demo/env.example deploy/demo/.env`, puis remplacer **chaque** repère `CHANGER…` : clé Django (`python -c "import secrets; print(secrets.token_urlsafe(60))"`), deux mots de passe PostgreSQL, les deux adresses de base (mots de passe identiques, encodés pour une URL s'ils contiennent des caractères spéciaux), `DEMO_DOMAIN`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`. Le fichier `.env` n'est jamais suivi par Git.
4. **Lancer :** `docker compose -f deploy/demo/docker-compose.yml --env-file deploy/demo/.env up -d --build`
5. **Mots de passe affichés une fois :** si `DEMO_PASSWORD` est vide, lire les mots de passe générés dans `docker compose -f deploy/demo/docker-compose.yml logs init`, puis les communiquer aux testeurs.
6. **Contrôler :** `https://demo.exemple.com/healthz/` répond ; se connecter avec chaque compte (voir `docs/DEMO.md`) ; vérifier le bandeau « Plateforme de démonstration ».

## Ce qui a été vérifié, et ce qui ne l'a pas été

**Vérifié :** `demo_init.sh` exécuté deux fois sur un PostgreSQL 16 jetable (rôles propriétaire et d'exécution distincts) : migrations, rôle créé, données fictives, seconde exécution sans effet ; le rôle d'exécution **ne peut ni modifier, ni effacer, ni vider** la piste d'audit, ni créer de table ; quatre comptes de démo se connectent derrière un proxy HTTPS simulé (`X-Forwarded-Proto`) ; un formulaire venant de `https://demo.exemple.com` est accepté, celui d'une autre origine est refusé (403) ; `check --deploy` avec les réglages du kit : seuls restent deux avertissements **volontaires** (HSTS étendu aux sous-domaines et préchargement, irréversibles : à décider une fois le domaine définitif) ; fichier compose validé par `docker compose config` ; huit sabotages du kit détectés par les tests.

**Non vérifié :** le lancement réel des quatre conteneurs (aucun démon Docker disponible pendant ce travail), l'obtention du certificat par Caddy (nécessite un vrai nom public), le comportement derrière un hébergeur précis.

## Ce que « quiconque peut tester » implique (à décider)

- **Comptes partagés :** avec `DEMO_PASSWORD`, tout le monde utilise les mêmes comptes fictifs ; les données se mélangent entre testeurs. Les modifications d'un testeur sont visibles des autres.
- **Fichiers déposés :** le module de documents accepte des fichiers (validés par type et taille) ; sur une démo ouverte, des inconnus peuvent en déposer. Prévoir de surveiller le volume `app-data` et de ne jamais y conserver de vraie donnée.
- **Pas de remise à zéro :** voulu (rien n'est jamais effacé). Pour repartir d'un état propre : **nouveau volume de base** (`docker compose down -v` sur la machine de démo uniquement), puis `up` ; la commande efface alors la démo, pas autre chose. À faire par un humain.
- **Relances de loyers :** l'envoi réel par e-mail est **désactivé** (`DJANGO_RENT_REMINDER_EMAIL=false`, le modèle de configuration le garde ainsi) ; ne l'activer qu'après la rotation des secrets (SEC-04) et le choix d'un vrai moteur d'e-mail. Les relances se téléchargent en PDF ou se marquent envoyées à la main.
- **E-mails :** console uniquement ; aucun message n'atteint de vraie boîte. Les liens d'invitation se lisent dans `docker compose logs app`.
- **Limitation des essais de connexion :** le cache est local à chaque processus gunicorn (2 par défaut) ; la limite effective est donc plus lâche. Acceptable pour une démo ; à reprendre avant une vraie production (SEC-08).
- **Page de connexion :** elle n'affiche pas les comptes. Les donner aux testeurs avec le guide `docs/DEMO.md` (ou décider d'ajouter un encart « comptes de démonstration », visible seulement en mode démo : petit incrément à part).
