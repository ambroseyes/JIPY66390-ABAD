# 27 — Liste de contrôle de mise en production (HTTPS, infrastructure, CI)

Cases à cocher par un humain sur le serveur ; rien n'a été exécuté sur 192.168.88.148. Légende : [x] prouvé dans le dépôt par test, [ ] à faire/valider en recette.

## Avant le déploiement
- [x] `DJANGO_DEBUG=false`, clé secrète obligatoire, `DJANGO_ALLOWED_HOSTS` sans joker (refus au démarrage) — `HoteAutoriseTests`
- [x] `check --deploy` : seul `security.W004` — `python scripts/verifier_production.py`
- [x] Cookies Secure/HttpOnly/SameSite, nosniff, `X-Frame-Options: DENY`, redirection HTTPS — `DurcissementNavigateurTests`
- [x] Pas de contenu mixte dans les gabarits — `ContenuMixteTests`
- [ ] `docker compose -f deploy/local/docker-compose.yml config` accepté (fait ici, sans `.env`)
- [ ] Redis démarre (entrée de l'image + `CHOWN/SETGID/SETUID`), `redis-cli ping` OK, processus sous l'utilisateur `redis` ; `docker compose up` : les cinq services démarrent avec `read_only` et `cap_drop: ALL` (db, proxy, cache à surveiller) — sinon relever la capacité manquante, ne pas retirer la protection globalement
- [ ] Proxy : `/.env`, `/.git/config`, `/reports/x`, `/x.dump` répondent 404 ; corps > 15 MB répond 413 ; `Server` absent
- [ ] `curl -sI https://…/` : `X-Frame-Options`, `Permissions-Policy`, `X-Content-Type-Options`, `Cache-Control: no-store` (pages connectées)
- [ ] Base et cache non joignables depuis l'extérieur de la machine ; seul le port du proxy est publié (`docker ps`)
- [ ] Autorité interne installée sur les appareils (P0-11) avant tout HSTS
- [ ] Sauvegarde chiffrée planifiée et restauration éprouvée (`docs/ops/SAUVEGARDE.md`)

## HSTS (décision humaine)
- [ ] Palier 1 `300` → palier 2 `86400` → palier 3 `15768000` ; `includeSubDomains`/`preload` seulement après validation (`09_HTTPS_TLS.md`)

## CI
- [ ] Accès administrateur du dépôt rendu, CI distante démarrée (aujourd'hui `startup_failure`)
- [ ] Premier passage du job `securite` : traiter les trouvailles de bandit/semgrep/pip-audit, puis épingler les versions
- [x] Secrets : `python scripts/analyse_secrets.py .` → 0 trouvaille (historique Git non couvert)

## Décisions en attente
Durée HSTS ; plafond de corps 15 MB ; épinglage des images par empreinte ; chiffrement du lien PostgreSQL ; durées de conservation des données ; restriction du `.env` du service `init`.
