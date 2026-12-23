# Avancement de la livraison — XXL-Lockimmo V2 Premium

**Mise à jour du 22/12/2026 : la section « État à jour » ci-dessous prévaut sur les tableaux datés de `2c8973a`.**

Branche `livraison/v2-premium`, HEAD `2c8973a` à la rédaction d'origine, déployé sur le serveur 192.168.88.148 (déploiement du 21/12/2026, voir `docs/EVOLUTION_MASTER_TRACKER.md` ligne « Déploiement du 2026-12-21 »). Point de départ de cette synthèse : `ff6236d`. Les commits cités sont ceux de `git log --oneline ff6236d..HEAD`.

Ce document consolide les fichiers par lot de `docs/livraison/avancement/`. Il ne remplace pas ces fichiers : le détail (route, rôle, scénario, assertion) y reste.

## État à jour (22/12/2026, HEAD `067009e`)

Détail et preuves : `docs/livraison/RAPPORT_INTERVENTION_2026-12-22.md`. Statuts : CONFIRMÉ, VÉRIFIÉ, À VÉRIFIER, BLOQUÉ, REPORTÉ, DÉCISION ATTENDUE.

| Sujet | Statut | Détail |
|---|---|---|
| Suite complète sur `067009e` | CONFIRMÉ | 3 837 tests, OK, 24 ignorés (journal complet lu). Elle porte sur le HEAD, **pas** sur le code déployé. |
| Suite complète sur `4446f45` (code déployé) | CONFIRMÉ | 3 830 tests, **7 échecs** : 6 dans `test_siret` (réponses 429 du limiteur partagé entre tests, défaut d'isolation des tests) et 1 dans `test_feuilles_de_style` (copies de travail d'agents prises pour des fichiers statiques). Aucun défaut applicatif établi. Ce commit n'a jamais eu de suite entièrement verte. |
| Code déployé sur la 148 | VÉRIFIÉ | Redéployé le 22/12/2026 à `574497b` (sauvegarde base `abad-20261222T124431Z.dump`, aucune migration, `manage.py check` sans erreur, `app` healthy). `ed5b809` et `23d4a38` sont en ligne. Poussé sur GitHub : `livraison/v2-premium` = `574497b`. |
| Pages publiques, 4 profils d'appareil (iPhone, iPad, Android téléphone et tablette) | VÉRIFIÉ | HTTP → 308 → HTTPS 200 `text/html`, aucun `Content-Disposition`, viewport présent, 17 ressources statiques en 200. Aucun appareil réel : À VÉRIFIER. |
| D-R-03 sur la 148 | VÉRIFIÉ / défaut CONFIRMÉ | Adresse neuve et adresse connue : même 302. Durée 1,45 s contre 0,05 s : l'existence d'une adresse reste devinable par la durée. |
| Redirection `http://` → `https://` (bogue du `.txt` sur mobile) | VÉRIFIÉ côté serveur (308) ; À VÉRIFIER sur téléphone | Cause : réponse 400 du proxy sans `Content-Type`. |
| Inscription → connexion → ≈ 60 pages d'espace, 3 types de compte, sur la 148 | VÉRIFIÉ | Requêtes HTTP seulement, aucun navigateur. |
| Rendu visuel, JavaScript, responsive sur appareil | À VÉRIFIER | Jamais mesuré sur un vrai appareil. |
| Tests PostgreSQL | À VÉRIFIER | Non exécutés. |
| Fédération Google / Microsoft / Apple réelle | BLOQUÉ | Identifiants absents (D-P1-01). |
| 5 documents juridiques sur 6 | BLOQUÉ / DÉCISION ATTENDUE | Non publiés ; textes finaux à fournir. |
| `master` | CONFIRMÉ | La demande de fusion n°90 (`4446f45`) est fusionnée dans `master` (`6074ec3`). `livraison/v2-premium` contient `master` et 7 commits de plus. |

## Légende des statuts

| Statut | Sens retenu ici |
|---|---|
| TODO | Rien de réalisé, ou aucune trace dans le dépôt |
| IN_PROGRESS | Commencé, des parties essentielles manquent |
| BLOCKED | Dépend d'un élément externe (identifiants, moteur, décision) |
| IMPLEMENTED | Code présent, preuve partielle ou absente |
| VERIFIED | Prouvé par un test nommé ou une mesure citée, avec réserves listées |
| DONE | Implémenté ET prouvé par un test ou une vérification réelle citée, sans réserve ouverte sur le périmètre annoncé |
| DEFERRED | Décision de ne pas traiter maintenant, motif écrit dans la source |

Quand un lot a une partie VERIFIED et une partie BLOCKED, le statut du lot est le plus bas des parties essentielles ; le détail suit.

## Preuves globales (état au moment de la rédaction)

| Preuve | Résultat | Réserve |
|---|---|---|
| Suite complète des tests | **3804 tests OK sur `e924999`** | Cette exécution porte sur `e924999`, pas sur HEAD. |
| Suite complète sur `2c8973a` (HEAD) | **Une seconde exécution était en cours au moment de la rédaction. Son résultat n'est pas connu.** | Écart `e924999..2c8973a` : un seul commit, `2c8973a` (boutons Google, Microsoft, Apple sur les pages d'inscription). Il n'est pas couvert par la suite complète tant que le résultat n'est pas connu. |
| Recette réelle sur le serveur, 21/12/2026 | Trois inscriptions (particulier, professionnel, entreprise) → connexion → espace → compte : **tous HTTP 200**, accueil « premiers pas » affiché | Résultat rapporté par l'opérateur de la livraison ; aucun journal de cette recette n'est stocké dans le dépôt. |
| CGU V1.0 | Texte validé le 21/12/2026 sans marque de projet (commit `6da1af7`, `core/documents_juridiques/cgu-1.0.fr.md`) ; **publiées le 21/12/2026** (information de l'opérateur). | La publication est une opération en base : elle ne laisse pas de trace dans le dépôt. Indice cohérent : sans CGU publiée en vigueur l'inscription répond 503 (`docs/DOCUMENTS_JURIDIQUES.md`), or les trois inscriptions ont abouti. C'est une déduction, pas une lecture de la base. |
| Tests PostgreSQL | Non exécutés dans cette livraison | Voir `docs/livraison/RECETTE.md`, section « Non prouvé ». |
| Couverture, CI complète (`scripts/ci.sh`) | Non rapportées ici | Aucune mesure fournie au rédacteur. |

## État par lot du mandat (`XXL-Lockimmo_Mission_Claude_Code_V2.md`, §3)

| Lot | Statut | Fichier source | Preuves | Ce qui manque |
|---|---|---|---|---|
| L0 Référence | IMPLEMENTED | aucun fichier L0 dans `docs/livraison/avancement/` | Dépôt identifié, `ff6236d` → `2c8973a` ; suite complète 3804 OK sur `e924999` | Pas de document de référence L0 (révision, six maquettes, fonctions vérifiables). Les 2 822 tests historiques ne sont pas rapprochés explicitement. Non VERIFIED faute de trace. |
| L1 Parcours pilote | VERIFIED | `avancement/L1-pilote.md` | `tests/test_pilote_fiche_bien.py` (11), `test_pilote_tresorerie.py` (22), `test_pilote_ocr.py` (42), `test_pilote_solde.py` (13), `test_pilote_questions.py` (14), `test_pilote_scenario.py` (3), `test_pilote_relance.py` (21) | OCR des scans (aucun moteur) ; langage libre (fournisseur de modèle non configuré). Voir D-L1-01, D-L1-07. |
| L2 Interface | IMPLEMENTED | `avancement/L2-ui.md` | `test_reacceptation_cgu.py` (17), `test_pied_l2.py` (4), `test_cookies_l2.py` (4), `test_impression_l2.py` (4) | Aucune validation visuelle ; dix tests de garde « non repassés » à l'époque, couverts depuis par la suite complète sur `e924999` mais pas par une relecture de ce fichier. Décisions D-L2-01, D-L2-02. |
| L3 Gérance | VERIFIED | `avancement/L3-gerance.md` | `test_l3_cycle_bail.py` (21), `test_l3_entree.py` (16), `test_l3_portail.py` (21), `test_l3_etat_lieux.py` (17) ; `e924999` ajoute un verrou de ligne contre la double création de bail | `md_syndic` et `md_transaction` : documentés, non développés (D-L3-06, D-L3-07). Dettes de relecture D-R-01, D-R-02 ouvertes. |
| L4 Pilotage | VERIFIED | `avancement/L4-pilotage.md` | `test_pilote_rentabilite.py` (19), `test_pilote_simulation_portefeuille.py` (20), `test_pilote_export_parite.py` (14) | Rentabilité = taux d'encaissement, pas un rendement (D-L4-01) ; aucune devise en base (D-L4-02). Automatisations : non développées. |
| L5 Terrain et connexions | TODO | aucun fichier | Aucune trace : pas de test, pas de commit nommant INV-10, INV-12, INV-13, INV-20 dans `git log` ; seul `abonnements/paiement.py` préexiste | Tout le lot. Le mandat exige que chaque capacité soit démontrée ou associée à une dépendance externe précise : cela n'est pas écrit. |
| L6 Consolidation | IN_PROGRESS | `dettes/R-relecture-fusion.md` | Relecture indépendante de l'état fusionné ; un défaut HAUT corrigé (`e924999`) ; suite complète 3804 OK sur `e924999` | 11 dettes de relecture ouvertes (D-R-01 à D-R-11) ; PostgreSQL non rejoué ; recette visuelle non faite ; résultat de la suite sur `2c8973a` inconnu. |

## État par chantier

### Chantier « inscription et authentification » — VERIFIED (réserve : fournisseurs réels BLOCKED)

Sources : `avancement/P-parcours.md`, `avancement/P1-auth.md`, `dettes/P1-auth.md`. Commits : `8053584`, `a909aa0`, `9a54de9`, `600103b`, `2a1f2d6`, `db6d035`, `ee80c7f`, `1cc6467`, `d30be49`, `6222b39`, `dcfd1ed`, `75a4b4b`, `5dca8e8`, `2c8973a`.

| Exigence | Statut | Preuve |
|---|---|---|
| Choix du type de compte (3 types), formulaires guidés | VERIFIED | `tests/test_parcours_ux.py` (19 tests, `ChoixDuTypeTests`), `tests/test_inscription_parcours.py` (5) |
| Inscription des 3 types, profil et preuve CGU créés | DONE | `test_each_account_type_signs_up_creates_its_profile_and_proof_then_reaches_its_space` + recette réelle serveur 21/12/2026 (3 types, HTTP 200) |
| Connexion après inscription, arrivée sur l'espace, « premiers pas » | DONE | `tests/test_premiers_pas.py` (14), `test_a_successful_signup_lands_on_the_login_page_…` + recette réelle serveur |
| Mauvais identifiants sans révéler l'existence du compte | VERIFIED | `test_wrong_credentials_never_reveal_…`, `RetourApresConnexionTests` (P1-3b) |
| E-mail déjà utilisé : message sur le champ | VERIFIED | `test_a_duplicate_email_is_explained_next_to_the_field_…`, `EmailDejaUtiliseTests`. Réserve : un refus reste visible, l'énumération n'est pas supprimée (D-P1-03, D-R-03) |
| Perte de session et retour à la page demandée (`next`) | VERIFIED | `accounts/retour_connexion.py` ; `test_p1_session_et_recuperation.RetourApresConnexionTests` (10 tests dans le module) |
| Récupération du mot de passe | VERIFIED | `RecuperationTests` |
| Limitation de débit des routes d'identités et du transfert de propriété | VERIFIED | `tests/test_p1_limitation.py` (7). Inscription par e-mail non limitée (D-P1-05) |
| États du compte | VERIFIED | `tests/test_p1_etats_compte.py` (4). Aucun module ne s'en sert pour restreindre (D-P1-06) |
| Connexion/inscription par Google, Microsoft, Apple : logique de validation (state, nonce, PKCE S256, issuer, audience, signature, expiration, `sub`) | VERIFIED **sur jetons de test signés** | `test_identites_jeton`, `test_identites_parcours`, `test_p1_fournisseurs` (4) ; fournisseur factice dans `tests/support_identites.py` |
| Type de compte conservé pendant le parcours par fournisseur (3 types × 3 fournisseurs) | VERIFIED (simulé) | `tests/test_p1_type_compte.py` (7) |
| Boutons « Continuer avec … » sur les 3 pages d'inscription par type | IMPLEMENTED + test | `2c8973a` ; `tests/test_inscription_federee_boutons.py` (3). Non couvert par la suite complète tant que le résultat sur `2c8973a` n'est pas connu |
| Preuve avec le vrai Google, Microsoft, Apple | **BLOCKED** | Aucun identifiant réel (D-P1-01) |
| Vérification de l'adresse e-mail par jeton | DEFERRED | D-P1-04 |
| Unicité de l'e-mail en base (index) | DEFERRED | Décision écrite dans `dettes/P1-auth.md`, preuve de l'index dans `tests/test_p1_unicite_email_base.py` (4), non appliqué |

### Chantier « responsive » — IN_PROGRESS

Source : `avancement/P2-responsive.md`. Commit : `0b6b924`, fusionné par `1b69ba7`. Outil de mesure : `docs/ux/verification/mesure_responsive.py` (Playwright, Chrome, largeurs 320, 390, 430, 768, 1024, 1280, 1920 et 640 = zoom 200 %).

| Défaut | Statut |
|---|---|
| Défilement horizontal du document (zoom 200 %) | VERIFIED (1 page → 0) |
| Fil d'Ariane tronqué | VERIFIED (~74 textes → 0 à 390 px) |
| Nom d'agence coupé | VERIFIED |
| Listes de filtres `.liste-inline` | VERIFIED |
| Effet de bord du fil d'Ariane à 320 px | VERIFIED |
| Champs nus de `/compte/*` (cibles < 44 px) | IN_PROGRESS : 3 pages restent, hors périmètre de ce chantier |
| 12 tableaux sans conteneur défilant accessible | IMPLEMENTED + test (`tests/test_responsive_p2.py`, 15 tests) |
| Modales bornées, plein écran ≤ 40 rem | IMPLEMENTED (test CSS ; **non mesuré en navigateur**) |

Réserves à lire telles quelles : rendu mesuré sur pages enregistrées chargées en `file://` ; aucun scénario d'ouverture du tiroir ou de la modale en navigateur ; 430 px non remesuré après la dernière retouche ; aucune vérification visuelle ; l'esthétique à 1920 px n'est pas évaluée.

### Chantier « consolidation » — IN_PROGRESS

| Élément | Statut | Preuve ou motif |
|---|---|---|
| Fusion des branches de lots dans `livraison/v2-premium` | VERIFIED | `520645c`, `1ec1d3c`, `d30be49`, `1b69ba7`, `5dca8e8` (merges) ; suite complète 3804 OK sur `e924999` |
| Relecture indépendante (sécurité, Django, qualité) | VERIFIED | `dettes/R-relecture-fusion.md` : aucun constat critique, un constat HAUT |
| Correction du constat HAUT (double création de bail) | DONE | `e924999` ; `test_a_stale_entry_never_creates_a_second_lease_when_a_concurrent_request_already_did` ; suite complète verte sur `e924999` |
| Autres constats de relecture (D-R-01 à D-R-11) | TODO | Voir `docs/livraison/DETTES.md` |
| Unicité d'application, absence de doublon avec `abad-staging` | VERIFIED | `docs/CONSOLIDATION_REPORT.md` (comparaison fichier par fichier au commit `a909aa0` : 0 différence de contenu) |
| Synchronisation GitHub | VERIFIED | `docs/GITHUB_SYNC_REPORT.md` (`git ls-remote`) |
| Tests PostgreSQL, couverture, recette visuelle, `scripts/ci.sh` | TODO | Non exécutés ou non rapportés |

## Comptage honnête

- Lots du mandat : 0 DONE, 3 VERIFIED (L1, L3, L4), 2 IMPLEMENTED (L0, L2), 1 IN_PROGRESS (L6), 1 TODO (L5). Aucun lot n'est DONE : chacun a une réserve écrite.
- Les six parcours Premium V2 (UI-01 à UI-06) et les vingt innovations (INV-01 à INV-20) ne sont pas recomptés ici ; le détail par identifiant est dans les fichiers par lot. Le tableau « route, rôle, résultat, test, limite, décision » exigé par le mandat (§9) pour chaque UI et INV n'a pas été produit par ce document.
- Non fait et à ne pas présumer : démonstration de trois minutes, captures des six parcours, patch complet vérifié sur copie propre, décision GO / NO-GO.


## Mise à jour du 22/12/2026 — poussée et déploiement de `8d04ef7`

| Élément | Statut | Preuve |
|---|---|---|
| Poussée GitHub `5cc835f..8d04ef7` | VERIFIED | `git rev-parse origin/livraison/v2-premium` = `8d04ef7` |
| Suite complète sur `8d04ef7` | VERIFIED (SQLite) | 3 878 tests, OK, 24 ignorés, 625 s |
| Déploiement sur la 148 | VERIFIED | sauvegarde `abad-20261222T135855Z.dump` ; conteneurs sains ; `check` sans anomalie ; 0 migration en attente (`RECETTE.md` « Déploiement du 22/12/2026 ») |
| SEC-01 (image sans `.env`) | VERIFIED pour l'image reconstruite | `ls` dans le conteneur ; rotation des secrets déjà exposés : non faite (DÉCISION) |
| SEC-02 durée d'inscription | VERIFIED sur la 148 | médianes 0,853 s / 0,845 s |
| SEC-04 / SEC-05 en-têtes | VERIFIED sur la 148 (CSP en rapport seul ; HSTS à 0) | `curl -sI` |
| Parcours E2E navigateur (`scripts/e2e/`) | VERIFIED en local | 14 pages × 5 largeurs, 0 anomalie (`docs/transformation/E2E_RESULTATS.md`) |
| Tests PostgreSQL, couverture, recette sur appareils réels, GO / NO-GO | TODO | non exécutés ; la livraison V2 Premium n'est pas déclarée terminée |

## Mise à jour du 22/12/2026 (suite) : déploiement de `0b4d8d9` et lots de mise à niveau

- Déployé sur le 148 : `0b4d8d9` (sauvegarde préalable, `manage.py check` sans problème, 0 migration en attente, `/`, `/XXL-IMMO`, `/healthz/` en 200). Le jeton fictif n'apparaît plus dans les journaux ; durée d'un échec de connexion égalisée (médianes 1,645 s / 1,637 s).
- Fusionné en local, NON déployé : SEC-07/09/10, SEC-11, index des échéances impayées, typages `md_finance`/`md_travaux`, gardes de tests, dossier de conception v2 importé dans `docs/conception_v2/`.
- Suite complète sur `8f78e09` : 3 994 tests, 1 échec corrigé ensuite par `ca17381` (non rejoué en suite complète).
- Avant tout déploiement des migrations : contrôler sur la base du 148 les durées de prêt non convertibles et les montants de travaux négatifs.

## Mise à jour du 23/12/2026 : déploiement de `5628280`, puis travaux PostgreSQL (poussés, non déployés)

**Déployé le 22/12/2026 (`5628280`, preuves dans `RECETTE.md`)** : SEC-07/09/10/11, AM-7 (index partiel `echeance_loyer_impayes`), AM-9 (durée de prêt en mois, montants de travaux positifs). Migrations `md_finance` 0008-0009, `md_locative` 0018, `md_travaux` 0009 appliquées avec le rôle propriétaire. SEC-09 et le plafond par adresse de SEC-07 mesurés sur la 148 ; le plafond de 20 échecs par compte entre adresses, SEC-10 et SEC-11 ne le sont pas.

**Poussé le 23/12/2026 (`b56bc1c`), non déployé** :

| Travail | Commits | Ce qui est prouvé | Ce qui ne l'est pas |
|---|---|---|---|
| Migrations depuis une base vide sous PostgreSQL 16 (P0-17) | `6c2d31d`, `d15eb57` | `migrate` complet, droits du rôle d'exécution, aller-retour des migrations récentes avec valeurs conservées, instance jetable détruite | `makemigrations --check` **sans argument reste à 1** (seule l'application `auth` est signalée, DB-04 : décision humaine) ; verrous sur grosses tables, concurrence |
| Sauvegarde chiffrée et restauration (P0-18) | `1bb8676`, `453d840` | sauvegarde chiffrée (`openssl`, AES-256), restauration identique sur données synthétiques (118 tables, 779 lignes), refus d'une mauvaise clé et d'un octet modifié | rien n'est installé ni planifié sur la 148 ; RPO 24 h et RTO 4 h sont des **propositions** ; stockage hors machine à décider ; fichiers téléversés non couverts |
| Garde sur les chiffres de la documentation (P0-09) | `572ff80`, `50091e6` | 12 mesures tirées du code, test qui compare le fichier généré à la mesure | ne vérifie pas le texte libre des autres documents |
| Suite complète sous PostgreSQL 16 (P0-16) | `124dd96` | un défaut réel corrigé (`select_for_update`, voir `RECETTE.md`) ; nettoyage des tests de concurrence | **rapport de l'agent non livré : nombre de tests, d'échecs et d'ignorés avant/après non confirmés** ; la suite n'a pas été rejouée en entier par moi |
| Ordre aléatoire des tests (P0-08, TEST-09) | `9785a60` | remise à zéro du cache `/readyz/` entre tests, script de garde | **rapport non livré : trois graines vertes non confirmées** |

Documentation : DB-08 corrigé (un « N+1 probable » est écarté après vérification, la vue précharge), DB-04 complété (l'e-mail n'est pas mis en minuscules à l'inscription : deux comptes `A@x.fr` et `a@x.fr` sont possibles, à confirmer sous PostgreSQL).

**Blocage** : la 148 est injoignable depuis le 23/12 ; la réinitialisation des mots de passe des 19 comptes de test, demandée, n'a pas été faite (une sauvegarde préalable est exigée).
