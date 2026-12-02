# Serveur local (Docker Compose)

Un serveur complet sur **votre machine** : application, PostgreSQL 16, Redis (sessions) et proxy HTTPS. Aucun nom de domaine, aucun compte d'hébergeur. Vérifié sur macOS avec colima (Docker 29) le 2026-12-02.

## Démarrer

```sh
colima start                       # si le moteur Docker n'est pas déjà lancé
sh scripts/local.sh up             # mode démonstration : données FICTIVES
# ou : sh scripts/local.sh up --sans-demo     # base vide : on crée ensuite le premier gérant
```

Le script génère `deploy/local/.env` (secrets aléatoires, droits 600, ignoré par Git), construit l'image, démarre, attend `/readyz/` puis affiche l'adresse : **https://localhost:8443/XXL-IMMO**.

- Mode démonstration : les mots de passe des comptes fictifs sont affichés **une seule fois** : `sh scripts/local.sh logs init`.
- Mode vide : `sh scripts/local.sh gerant gerant@exemple.fr "Mon agence"` affiche un lien d'activation à usage unique (voir `PREMIER_GERANT.md`).

## Le certificat HTTPS

Caddy émet le certificat avec sa propre autorité interne : le navigateur avertit tant qu'elle n'est pas approuvée.
`sh scripts/local.sh certificat` exporte le certificat racine (`~/abad-local-racine.crt`) et affiche la commande pour l'approuver sur macOS. Approuver une autorité locale est une décision de confiance **sur votre machine** : ne le faites que pour ce serveur.

## Au quotidien

| Besoin | Commande |
|---|---|
| état et santé | `sh scripts/local.sh etat` |
| journaux (JSON) | `sh scripts/local.sh logs [app\|db\|proxy\|init]` |
| sauvegarde | `sh scripts/local.sh sauvegarde` → `~/abad-sauvegardes/abad-AAAAMMJJ….dump` (dossier 700, fichier 600) |
| arrêter (données conservées) | `sh scripts/local.sh arreter` |
| tout supprimer (après confirmation `OUI`) | `sh scripts/local.sh detruire` |
| métriques | `curl -k -H "Authorization: Bearer $(grep ^METRICS_TOKEN= deploy/local/.env \| cut -d= -f2)" https://localhost:8443/metrics/` |

Restaurer une sauvegarde : `docker compose -f deploy/local/docker-compose.yml --env-file deploy/local/.env exec -T db sh -c 'pg_restore -U "$POSTGRES_USER" -d NOM_BASE --no-owner' < fichier.dump` dans une base vide. Une restauration vérifiée sur cette installation (94 tables, 2 agences, 77 échéances) est consignée ci-dessous.

## Ce que garantit le kit

- **Un seul port publié** : le proxy, sur `127.0.0.1:8443`. L'application et la base n'en publient aucun. Pour ouvrir au réseau local : `LOCAL_BIND=0.0.0.0` dans `deploy/local/.env`, puis ajouter l'adresse de la machine à `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS` et `LOCAL_HOST` : **à vos risques**, le certificat et les comptes de démonstration ne sont pas faits pour cela.
- **Sessions dans Redis** : service `cache`, réseau interne, mot de passe aléatoire, données persistées. Une installation créée avant cet ajout est complétée au prochain `sh scripts/local.sh up` (les secrets existants ne changent pas).
- **Deux rôles de base de données** : l'application n'a pas les droits du propriétaire ; seul le service `init` (migrations, droits) reçoit les identifiants propriétaire.
- **Aucun secret dans le dépôt** : `.env` est généré localement. Mode démonstration : e-mails affichés dans la console, relances automatiques désactivées.
- Connexion à la base **sans TLS** (`sslmode=disable`) : le trafic reste sur le réseau privé de Docker, et l'image PostgreSQL n'a pas de TLS. En production, TLS est exigé par `src/dburl.py`.

## Limites connues

- Pas de sauvegarde automatique planifiée ni de copie hors machine : à ajouter (cron, `scripts/local.sh sauvegarde`) selon vos objectifs de reprise (D-SAAS-4).
- Les journaux restent dans Docker (pas de collecte centralisée : D-SAAS-3).
- HSTS désactivé en local ; l'adresse du navigateur doit être `localhost`.
- Redémarrage automatique : `restart: unless-stopped`, mais colima doit lui-même démarrer avec la session (`brew services start colima`).
- Cette machine héberge d'autres conteneurs : le kit n'utilise que le port 8443.

## Contrôles effectués le 2026-12-02

`/readyz/` et `/healthz/` : 200 ; connexion du gérant de démonstration : redirection vers l'accueil, tableau de bord affiché ; `/metrics/` : 403 sans jeton, 200 avec ; un POST sans jeton CSRF : 403 ; port 80 fermé ; sauvegarde puis restauration dans une base temporaire : 94 tables, 2 agences, 77 échéances de loyer, base temporaire supprimée.
