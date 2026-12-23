# Redis : vérification du démarrage et du redémarrage — À EXÉCUTER AVANT RECETTE

Statut : **NON PROUVÉ** (Docker arrêté à la rédaction ; aucun conteneur n'a été lancé).

## Pourquoi
Le service `cache` de `deploy/local/docker-compose.yml` retire toutes les capacités (`cap_drop: [ALL]`) puis n'en rend que trois : `CHOWN`, `SETGID`, `SETUID`. L'entrée de l'image `redis:7-alpine` démarre en root, parcourt `/data` pour rendre à `redis` les fichiers qui ne lui appartiennent pas (`CHOWN`), puis abaisse ses privilèges (`SETUID`, `SETGID`). Les capacités sont donc la liste minimale supposée ; le test `test_redis_keeps_exactly_the_capabilities_the_image_entrypoint_needs` la verrouille.

**Risque identifié par la relecture (non prouvé) :** sans `DAC_READ_SEARCH`, le `find` de l'entrée pourrait échouer à parcourir `appendonlydir` (mode 0700, propriétaire `redis`) au SECOND démarrage, une fois le dossier créé par un premier lancement ; le conteneur sortirait alors en boucle (`restart: unless-stopped`).

## Procédure (sur la machine de recette, jamais sur la production sans sauvegarde)
```sh
cd deploy/local
docker compose up -d cache && sleep 5
docker compose exec cache sh -c 'redis-cli -a "$REDIS_PASSWORD" --no-auth-warning ping'      # attendu : PONG
docker compose exec cache ps -o user,pid,args | grep redis-server                              # attendu : utilisateur redis
docker compose exec cache redis-cli -a "$REDIS_PASSWORD" --no-auth-warning set sonde 1         # écrit dans appendonlydir
docker compose down                                                                            # volume conservé
docker compose up -d cache && sleep 5                                                          # SECOND démarrage, même volume
docker compose ps cache                                                                        # attendu : « healthy », 0 redémarrage
docker compose logs --tail 30 cache                                                            # attendu : aucune erreur « Permission denied »
docker compose exec cache sh -c 'redis-cli -a "$REDIS_PASSWORD" --no-auth-warning get sonde'   # attendu : "1" (persistance)
```
Faire aussi l'essai avec un volume existant créé par l'ancienne configuration (fichiers appartenant à root).

## Correction de repli si le second démarrage échoue
1. **Option A (la plus petite)** : ajouter `DAC_READ_SEARCH` à `cap_add` du service `cache` (`[CHOWN, DAC_READ_SEARCH, SETGID, SETUID]`) et mettre à jour le test qui verrouille la liste, avec la preuve de l'échec observé.
2. **Option B (sans entrée root)** : `user: redis` dans le compose, `cap_add` supprimé, et volume pré-chowné une fois (`docker run --rm -v <volume>:/data alpine chown -R 999:1000 /data` : vérifier l'uid/gid dans l'image avec `docker run --rm redis:7-alpine id redis`). Le processus ne passe alors jamais par root.
Ne rien ajouter « à l'aveugle » : l'option choisie dépend de l'erreur observée.
