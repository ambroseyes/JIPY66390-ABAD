# Rapport d'état — plateforme XXL-LOCKIMMO sur le serveur 192.168.88.148:9011

> **Mise à jour du 22/12/2026 (fin d'intervention)** : les §5 à §7 ci-dessous décrivent l'état au moment de la passe de test. Depuis : le correctif d'isolation est commité (`8c66a71`), `ed5b809` et `23d4a38` sont fusionnés localement, la suite complète sur `067009e` donne 3 837 tests OK (24 ignorés), mais rien n'est poussé ni redéployé. État à jour et décisions : `RAPPORT_INTERVENTION_2026-12-22.md`.

Date : 22/12/2026 · Version déployée : `4446f45` (branche `livraison/v2-premium`, poussée sur GitHub) · Méthode : inventaire du code et de la documentation (lecture seule), puis requêtes HTTP sur le serveur en anonyme et connecté avec 3 types de compte. **Aucun navigateur ni appareil réel n'a été utilisé** : le rendu visuel, le JavaScript et le responsive ne sont pas prouvés.

## 1. Synthèse

- La plateforme répond : toutes les pages publiques et protégées testées (≈ 375 requêtes) répondent sans erreur 500, sans ressource cassée, et les routes protégées redirigent bien vers la connexion.
- **Bogue du fichier `.txt` sur téléphone et tablette : cause identifiée côté proxy, pas côté application** (voir §4). Correctif proposé, non appliqué.
- **La suite de tests complète sur `4446f45` n'est pas verte** : 7 échecs sur 3 830 (voir §5). Aucun n'est un défaut de l'application ; un correctif de test est prêt, non committé.
- Non prêt pour une ouverture publique : 5 documents juridiques sur 6 non publiés, identifiants Google/Microsoft/Apple absents, en-têtes de sécurité incomplets.

## 2. Fonctionnalités implémentées et déployées

Règle de preuve : « implémenté + testé » = la route existe ET un fichier de test nommé existe ; les assertions n'ont pas été relues une à une. Le code déployé est celui de `4446f45`.

| Domaine | État | Routes principales |
|---|---|---|
| Inscription (3 types : particulier, pro, entreprise), preuve d'acceptation des CGU | Implémenté + testé, **vérifié sur le serveur** | `/creation-comptes/`, `/creer-comptes/<type>` |
| Connexion, déconnexion, récupération de mot de passe, limitation de débit | Implémenté + testé, vérifié sur le serveur | `/XXL-IMMO`, `/logout/`, `/reinitialiser-mot-de-passe/` |
| Fédération Google / Microsoft / Apple | Implémenté + testé **sur jetons de test signés uniquement** ; avec les vrais fournisseurs : **bloqué** (identifiants absents, D-P1-01) | `/identites/<fournisseur>/connexion`, `/retour` |
| Profils, complétude, premiers pas, sessions | Implémenté + testé, vérifié | `/XXL-IMMO/accueil`, `/mon-compte/…` |
| Évolution de compte, organisation, abonnement | Implémenté + testé, vérifié (affichage) | `/compte/evolution/`, `/compte/organisation/`, `/abonnement/` |
| Paiement | **Partiel** : contrat de notification seulement, aucun fournisseur réel | `/paiements/<code>/notification/` |
| Agences, équipe, rôles, invitations, isolation par agence | Implémenté + testé (isolation couverte par de nombreux tests) | `/XXL-IMMO/mes-agences/`, `/equipe/` |
| Gérance locative : biens, locataires, baux, cycle de vie, entrée du locataire | Implémenté + testé, pages d'ajout vérifiées | `/XXL-IMMO/md_locative/…` |
| Portail locataire (lien par jeton), état des lieux, loyers, règlements, quittances PDF, relances | Implémenté + testé ; pages à identifiant **non testées sur le serveur** (pas de données) | `portail/<jeton>/`, `/md_etat_lieu/…` |
| Trésorerie, rapprochement, exports du relevé CSV / XLSX / PDF | Implémenté + testé ; exports non testés sur le serveur | `reglements/…` |
| Dépôt du bail et lecture OCR | **Partiel** : aucun moteur OCR (D-L1-01, bloqué) | `baux/<pk>/depot/` |
| Rentabilité | **Partiel** : taux d'encaissement, pas un rendement (D-L4-01) | `reglements/rentabilite/` |
| Mandats et propriétaires, GED, travaux, comptabilité, conformité, prêts, extranet | Implémenté + testé, pages vérifiées | `/XXL-IMMO/md_reg/`, `md_GED/`, `md_travaux/`, `md_cptable/`, `md_conformite/`, `md_finance/`, `md_extranet/` |
| Documents juridiques + réacceptation des CGU | **CGU V1.0 publiées** ; 5 autres : « non publié » | `/conditions-generales/`, `/mentions-legales/`… |
| Tableau de bord, tâches, maintenance, graphe, santé | Implémenté + testé, vérifié | `/XXL-IMMO/taches/`, `/graphe/`, `/healthz/` |
| Responsive / mobile | **Partiel** : tests automatiques, **jamais mesuré sur appareil** | — |
| **Non implémenté** | `md_syndic`, `md_transaction` ; vérification d'e-mail par jeton (D-P1-04) ; paiement réel ; portails par rôle, assistant, workflows (INV-07/14/16, d'après le tracker) | — |

## 3. Résultats des tests sur le serveur

- **Anonyme (≈ 130 requêtes)** : pages publiques 200 en `text/html`, un seul `<h1>`, `viewport` et `lang="fr"` présents, aucun `Content-Disposition`. 19 ressources statiques (CSS, JS, police, images) toutes en 200 avec le bon type. 34 routes protégées en 302 vers la connexion, `/metrics/` en 403, aucun export accessible. iPhone, iPad, Android et ordinateur reçoivent des réponses identiques.
- **Connecté, 3 types (≈ 245 requêtes)** : inscription → connexion → ≈ 60 pages d'espace : toutes en 200, sans erreur. Déconnexion fonctionnelle, accès refermé ensuite. Réinitialisation de mot de passe sans fuite d'existence du compte.
- **Non testé** : soumission des formulaires de création (bien, bail, locataire, mandat, document…), pages à identifiant, téléchargements et exports, réception des e-mails, JavaScript, rendu visuel, isolation entre agences sur le serveur.
- 4 comptes de recette ont été créés (adresses `recette-<type>-<horodatage>@exemple.test`) ; ils sont laissés en place, aucun compte n'est supprimé.

## 4. Défauts constatés sur le serveur

**Majeur**
1. **Fichier `.txt` sur téléphone et tablette.** Cause : le proxy Caddy répond au HTTP simple sur le port 9011 par `HTTP/1.0 400`, **sans aucun en-tête** (donc sans `Content-Type`), avec le texte « Client sent an HTTP request to an HTTPS server. ». Le navigateur mobile le traite comme un fichier à télécharger. En HTTPS, les pages sont correctes. Configuration en cause : `deploy/local/Caddyfile` (`auto_https disable_redirects`, aucun écouteur HTTP). Correctif proposé : écouteur `http_redirect` de Caddy 2.11.9 pour rediriger `http://` vers `https://`. **Non appliqué** (modifie le serveur). Non reproduit sur un vrai téléphone.
2. **Certificat auto-signé** : tant que l'autorité interne de Caddy n'est pas installée sur l'appareil, le téléphone affiche un avertissement et peut bloquer l'accès.
3. **Lien cassé** : `/conditions-generales/nouvelle-version/` en anonyme redirige vers `/accounts/login/`, qui répond 404 (la connexion est sur `/XXL-IMMO`). Cause probable : `LOGIN_URL` non réglé pour ces vues.
4. **5 documents juridiques sur 6 non publiés** (CGV, mentions légales, confidentialité, DPA, cookies) : obligatoires avant ouverture au public. Le pied de page ne lie que les CGU.

**Mineur**
5. `<title>` de `/compte/organisation/` contient du HTML brut (`Organisation<section aria-labelledby=…`) : bloc `title` mal fermé dans le gabarit.
6. En-têtes absents : HSTS, CSP, Permissions-Policy ; pas de `Cache-Control` sur les pages HTML de connexion/inscription ; statiques en `max-age=60`.
7. `/robots.txt`, `/sitemap.xml`, `/favicon.ico` : 404.
8. Aucune route de changement de mot de passe (seule la réinitialisation par e-mail) : à confirmer côté produit.
9. Le port 9010 de la même machine répond en HTTP clair pour un autre service : peut prêter à confusion sur mobile (hors périmètre de ce projet, non touché).

## 5. Suite de tests complète sur `4446f45`

Résultat : **3 830 tests, 7 échecs, 0 erreur, 24 ignorés** (la dernière suite verte portait sur `2c8973a` : 3 807 tests). Les « 20 erreurs » vues plus tôt venaient du disque plein, pas du code.
- **6 échecs dans `tests/test_siret.py`** : réponses `429` du limiteur d'inscription (compteur par adresse dans un cache partagé entre tests, non vidé par ce module). Reproduit (3 échecs avec `test_error_handlers` exécuté avant) et corrigé en vidant le cache dans `setUp` (`tests/test_siret.py`, +2 lignes, **non committé**). Après correctif : 20 tests OK sur cet enchaînement. La suite complète n'a pas encore été rejouée avec ce correctif.
- **1 échec dans `test_feuilles_de_style`** : les copies de travail des agents (`.claude/worktrees/…`) étaient prises pour des fichiers statiques en double. Elles ont été retirées (leurs branches restent).
- L'agent D-R-03 signale la même fragilité d'isolation pour `test_acceptation_juridique` (429 après `test_error_handlers`), existante sur `4446f45` : à traiter de la même façon.

## 6. Travaux produits pendant cette passe (locaux, non poussés, non déployés)

- `ed5b809` (branche `worktree-agent-acade56358241fff8`) : D-R-08b, le lien du portail passe par `reverse` ; `tests.test_l3_portail` 33 tests OK.
- `23d4a38` (branche `worktree-agent-a96fc6a85e73587ee`) : D-R-03, l'inscription par e-mail ne révèle plus si une adresse existe (même réponse ; e-mail d'information sans lien au titulaire). Reste hors périmètre : fusion sur e-mail fournisseur non vérifié, unicité annoncée par le formulaire de profil, écart de durée du hachage.
- Les deux commits ont été relus (secrets, gestion d'erreurs d'E/S, nommage) : rien à signaler. Point d'attention : un anonyme peut déclencher un e-mail d'information vers une adresse existante ; borné par le limiteur (20 par 5 min et par adresse client).

## 7. Décisions et éléments attendus de l'utilisateur

1. Appliquer le correctif de redirection HTTP→HTTPS au `Caddyfile` et recharger **uniquement le proxy** de la 148.
2. Committer le correctif de test `test_siret`, puis rejouer la suite complète.
3. Fusionner (ou non) `ed5b809` et `23d4a38` dans `livraison/v2-premium`, puis pousser et déployer.
4. Ouvrir une demande de fusion : la branche par défaut est `master` (pas `main`) et a avancé (`6074ec3`) indépendamment ; à réconcilier d'abord.
5. Mise en service : identifiants OAuth des 3 fournisseurs, e-mail du premier gérant et nom d'agence, texte final des 5 documents juridiques, installation du certificat interne sur les appareils.
6. Décision métier D-R-04 : un bail sorti ferme-t-il le portail locataire (téléchargement des quittances) ?
