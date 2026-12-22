# Rapport d'intervention — 22/12/2026

Branche `livraison/v2-premium`, HEAD de code `067009e`. Code déployé sur le serveur 192.168.88.148 : `4446f45` + `Caddyfile` modifié. **La livraison V2 Premium n'est pas déclarée terminée** : ce document donne un état factuel pour décider GO / NO-GO.

Statuts : **CONFIRMÉ** (prouvé par un journal ou une mesure lue) · **VÉRIFIÉ** (contrôle réel fait, réserves écrites) · **À VÉRIFIER** · **BLOQUÉ** · **REPORTÉ** · **DÉCISION ATTENDUE**.

## 1. Opérations réellement effectuées

| # | Opération | Où | Statut |
|---|---|---|---|
| 1 | Poussée de `4446f45` sur `livraison/v2-premium` (avance rapide, sans force) ; `fix/login-button-and-lint` déjà à `4446f45` | GitHub | CONFIRMÉ |
| 2 | Sauvegarde de la base avant déploiement : `~/abad-sauvegardes/abad-20261222T095128Z.dump` | 148 | CONFIRMÉ |
| 3 | Envoi du code `4446f45` (`git archive`), `.env` du serveur non touché ; reconstruction de `app` et `init`, `docker compose up -d` | 148 | CONFIRMÉ |
| 4 | Sauvegarde du `Caddyfile` (hôte et conteneur) : `~/abad-sauvegardes/Caddyfile-20261222T120017Z.bak` et `Caddyfile-conteneur-…bak` ; validation (`caddy validate` : valide) ; écriture du nouveau `Caddyfile` ; recréation du **seul** conteneur `proxy` (`--no-deps --force-recreate`) | 148 | CONFIRMÉ |
| 5 | Tests HTTP anonymes et connectés (≈ 375 requêtes), 3 types de compte | 148 | VÉRIFIÉ |
| 6 | Correctif d'isolation de `test_siret` (`cache.clear()`), réécriture d'un test ancien contredit par D-R-03 | dépôt local | CONFIRMÉ |
| 7 | Fusion locale des commits `ed5b809` (D-R-08b) et `23d4a38` (D-R-03) dans `livraison/v2-premium` | dépôt local | CONFIRMÉ |
| 8 | Retrait de 4 copies de travail (`~/liv-securite`, `~/liv-qualite`, 2 copies d'agents) ; leurs branches sont conservées | local | CONFIRMÉ |

Note sur les comptes de recette : 10 comptes `recette-<type>-…@exemple.test` ont été créés pendant cette passe (3 + 3 + 4) ; aucun n'a été supprimé. Leur purge est une **DÉCISION ATTENDUE**.

**Non fait** : aucune poussée de `067009e` ni des fusions, aucun redéploiement du code applicatif (`ed5b809`, `23d4a38` non déployés). Le `Caddyfile` du dépôt a été aligné sur celui du serveur (commit `1a079fc`).

## 2. Commits concernés

| Commit | Objet |
|---|---|
| `8c66a71` | test : `cache.clear()` dans `SiretRegistrationTests.setUp` (le limiteur d'inscription est partagé entre modules) |
| `1a079fc` | deploy : `http_redirect` dans le `Caddyfile` local (déjà appliqué sur la 148) |
| `ed5b809` (agent) → `f4e1107` | D-R-08b : lien du portail via `reverse` |
| `23d4a38` (agent) → `c7a8611` | D-R-03 : inscription par e-mail sans énumération d'adresses |
| `067009e` | test : test ancien aligné sur le contrat D-R-03 |

`master` : la demande de fusion n°90 (`4446f45`) est fusionnée dans `origin/master` (`6074ec3`, contenu identique à `4446f45`). `livraison/v2-premium` contient `master` et 7 commits de plus ; aucun conflit.

## 3. Résultats des tests, avant et après

| État | Résultat | Statut |
|---|---|---|
| `2c8973a` (dernière suite verte d'origine) | 3 807 tests OK | CONFIRMÉ (AVANCEMENT d'origine) |
| `4446f45`, première exécution | 20 erreurs `test_documents_b3` : disque local plein, pas le code ; exécution isolée : 15 tests OK | CONFIRMÉ |
| `4446f45`, journal complet | **3 830 tests, 7 échecs, 24 ignorés** : 6 dans `test_siret` (429 du limiteur), 1 dans `test_feuilles_de_style` (copies d'agents dans `.claude/worktrees`) | CONFIRMÉ |
| `4446f45` + correctif d'isolation, sans copies d'agents | 3 830 tests, OK, 24 ignorés | CONFIRMÉ |
| Après fusion des deux commits (`c7a8611`) | **3 837 tests, 1 échec** : test ancien `EmailDejaUtiliseTests`, qui attendait l'ancienne page de refus | CONFIRMÉ |
| Après réécriture de ce test (`067009e`) | **3 837 tests, OK, 24 ignorés** | CONFIRMÉ |

Lecture : **le code déployé (`4446f45`) n'a jamais eu de suite entièrement verte** en l'état ; les échecs étaient des défauts d'isolation des tests, non des défauts applicatifs établis. La suite verte porte sur `067009e`, qui n'est pas déployé. Journaux complets conservés dans le répertoire temporaire de la session, non versionnés.

Le test réécrit protège la même garantie (ne pas révéler qu'un compte existe ; orienter vers la connexion et la récupération) : elle passe maintenant par l'e-mail d'information (texte seul, sans lien) et la réponse est la même 302 que pour une adresse neuve. **DÉCISION ATTENDUE** : confirmer cette conception.

Le `cache.clear()` n'a pas été ajouté ailleurs : la même fragilité d'ordre existe entre `test_error_handlers` et `test_acceptation_juridique` (observée par l'agent sur une copie, absente de la suite complète) → dette à traiter (REPORTÉ).

## 4. Vérifications sur le serveur 148

Voir `docs/livraison/RECETTE.md`, section « Recette du 22/12/2026 sur le serveur ». En résumé :
- VÉRIFIÉ : pages publiques, 19 ressources statiques, 34 routes protégées refermées, inscription et connexion des 3 types, ≈ 60 pages d'espace par type sans erreur 500, déconnexion, réponses identiques pour iPhone, iPad, Android et ordinateur.
- **Bogue du `.txt` sur téléphone et tablette** : cause CONFIRMÉE par les en-têtes (le proxy répondait `400` sans `Content-Type` au HTTP simple). Après correctif : `308` vers `https://`, services `app`, `db`, `cache` inchangés. À VÉRIFIER sur un vrai téléphone.
- Non testé : formulaires de création, pages à identifiant (état des lieux, portail), exports et téléchargements, réception d'e-mails, JavaScript, rendu visuel, isolation entre agences sur le serveur.

## 5. Anomalies encore présentes

| Anomalie | Gravité | Statut |
|---|---|---|
| Correctifs `ed5b809` et `23d4a38` non déployés ; HEAD ≠ code du serveur (6 fichiers de code) | information | CONFIRMÉ |
| Certificat auto-signé : avertissement sur téléphone tant que l'autorité interne n'est pas installée | majeure | CONFIRMÉ |
| 5 documents juridiques sur 6 « non publié » (CGV, mentions légales, confidentialité, DPA, cookies) | majeure pour une ouverture publique | BLOQUÉ (textes) |
| Fédération Google / Microsoft / Apple avec les vrais fournisseurs | majeure | BLOQUÉ (identifiants, D-P1-01) |
| Lien de réacceptation des CGU vers `/accounts/login/` (404) | majeure | CONFIRMÉ, non corrigé |
| `<title>` de `/compte/organisation/` contient du HTML brut | mineure | CONFIRMÉ, non corrigé |
| HSTS, CSP, Permissions-Policy absents ; pas de `Cache-Control` sur les pages de connexion/inscription | mineure | CONFIRMÉ |
| `robots.txt`, `sitemap.xml`, `favicon.ico` en 404 | mineure | CONFIRMÉ |
| Fuites d'existence restantes : nom d'entreprise, téléphone, SIREN/SIRET annoncés par les formulaires ; fusion sur e-mail fournisseur non vérifié ; écart de durée de réponse non mesuré | moyenne | À VÉRIFIER / REPORTÉ (D-R-03 reste PARTIEL) |
| Un anonyme peut déclencher un e-mail d'information vers une adresse existante | faible | borné par le limiteur (20 / 5 min par client) |
| Tests PostgreSQL non exécutés ; couverture et `scripts/ci.sh` non rapportés | moyenne | À VÉRIFIER |
| Responsive : jamais mesuré sur appareil | moyenne | À VÉRIFIER |
| OCR (D-L1-01), paiement réel (INV-13), `md_syndic` et `md_transaction`, vérification d'e-mail par jeton (D-P1-04) | selon lot | BLOQUÉ / REPORTÉ |
| Port 9010 de la même machine : autre service en HTTP clair (hors projet, non touché) | information | CONFIRMÉ |

## 6. Décisions humaines nécessaires

1. Pousser `067009e` (7 commits de plus que `master`) et ouvrir une demande de fusion vers `master` ? **DÉCISION ATTENDUE**.
2. Redéployer le code applicatif `067009e` sur la 148 (D-R-03, D-R-08b) ? **DÉCISION ATTENDUE**.
3. Confirmer la conception D-R-03 (pas de page de refus, e-mail d'information sans lien). **DÉCISION ATTENDUE**.
4. D-R-04 : un bail sorti ferme-t-il le portail locataire (téléchargement des quittances) ? **DÉCISION ATTENDUE**.
5. Purger ou garder les comptes de recette. **DÉCISION ATTENDUE**.
6. Fournir : identifiants OAuth des 3 fournisseurs, e-mail du premier gérant et nom d'agence, texte final des 5 documents juridiques, installation du certificat interne sur les appareils.
7. Corriger les défauts mineurs listés au §5 (lot à définir).

## 7. Éléments pour la décision GO / NO-GO

- **Pour un usage de recette interne** : le serveur répond, les 3 inscriptions et ≈ 60 pages par type fonctionnent, le code est cohérent avec une suite entièrement verte sur le HEAD (hors serveur). Le bogue mobile a un correctif appliqué, à confirmer sur appareil.
- **Pour une ouverture publique** : conditions non remplies (documents juridiques, vrais fournisseurs d'identité, en-têtes de sécurité, certificat, validation mobile réelle, PostgreSQL).
- La suite entièrement verte porte sur un HEAD **non déployé**. Aucune affirmation de réussite n'est faite au-delà des statuts ci-dessus.

La décision GO / NO-GO appartient à l'utilisateur.
