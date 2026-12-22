# 08 — Registre consolidé de la dette technique

Date : 22/12/2026 · Branche `livraison/v2-premium` · dépôt lu à `3affcc0` ; suite complète du 22/12/2026 sur `4695b5d` (3 853 tests, OK, 24 ignorés, **SQLite, pas PostgreSQL**) · serveur de recette 192.168.88.148 : code `574497b` (`docs/livraison/AVANCEMENT.md`). **Les correctifs du 22/12/2026 postérieurs à `574497b` ne sont pas déployés.**

> **Mise à jour du 22/12/2026 après déploiement (prévaut sur les lignes ci-dessous qui disent « non déployé »).** `livraison/v2-premium` a été poussée sur GitHub (`5cc835f..8d04ef7`) puis déployée sur la 148 après sauvegarde de la base (`abad-20261222T135855Z.dump`). Suite complète sur `8d04ef7` : **3 878 tests, OK, 24 ignorés**, SQLite (PostgreSQL non exécuté). Vérifié sur la 148 : conteneurs sains, `manage.py check` sans anomalie, aucune migration en attente, `.env` absent de l'image `app` reconstruite (SEC-01 pour cette image), `Cache-Control: no-store, private`, `Permissions-Policy` et CSP en rapport seul présents (SEC-04, SEC-05), page protégée sans session → 302 vers `/XXL-IMMO?next=…` (UX-02), durée d'inscription égalisée (SEC-02 : médianes 0,853 s / 0,845 s). **CH-03, CH-05, CH-12 (hors HSTS), CH-18 et CH-30 sont donc déployés** ; HSTS, CSP bloquante, journaux gunicorn (jetons dans le chemin), rotation des secrets, certificat de confiance et SEC-03 restent ouverts. Les chiffres de P0 sont recalculés dans `09_MASTER_ROADMAP.md` §2.2.


Ce registre est un **index**. Il reprend chaque constat par son identifiant et renvoie à la source ; il ne réécrit ni la preuve, ni la correction, ni le test de clôture, qui restent dans :
`01_ARCHITECTURE_AS_IS.md`, `03_MODULE_AUDIT_MATRIX.md`, `04_SECURITY_ASSESSMENT.md` (SEC), `05_DATABASE_ASSESSMENT.md` (DB), `06_UX_UI_AUDIT.md` (UX), `07_TESTING_ASSESSMENT.md` (TEST), `docs/livraison/DETTES.md` (D-L*, D-P1-*, D-R-*), `docs/DETTES_TECHNIQUES.md` (D-FIN, D-PERF, D-SAAS, D-IAM, D-QA, D-GOV, D-REV).

## 0. Règles de lecture

Statuts : **CONFIRMÉ** (preuve directe lue), **VÉRIFIÉ** (contrôle réel, réserves dans la source), **À VÉRIFIER**, **BLOQUÉ** (dépendance externe), **REPORTÉ** (décision de ne pas traiter maintenant), **DÉCISION ATTENDUE** (attend un humain). Ces statuts se rapportent au constat. L'état de la **correction** s'écrit à part :

| État de correction | Condition exigée |
|---|---|
| **corrigé en local, non déployé** | commit identifié + au moins un test nommé qui couvre la correction + suite verte sur le HEAD ; le serveur de recette n'exécute pas ce commit |
| **corrigé en local (hors déploiement)** | idem, mais le changement ne concerne que du code de test (rien à déployer) |
| **partiel** | une part du constat est couverte par un test, le reste ne l'est pas ; la part non couverte est écrite |
| **non corrigé** | aucun commit, ou commit sans test |

**Une dette n'est « corrigée » que si un test la couvre.** Une correction n'est « déployée » que si le serveur exécute le commit : aucune correction du 22/12/2026 ne l'est.

Les identifiants `ARCH-*` et `MOD-*` sont **attribués par ce registre** : `01` et `03` n'en portent pas ; chaque ligne cite la section source. Les gravités viennent des sources ; pour `ARCH-*` et `MOD-*` elles reprennent le « Risque » de `03` ou sont étiquetées « non qualifiée ».

## 1. Corrigé le 22/12/2026 (et ce qui ne l'est pas)

| ID | Commit(s) | Test qui couvre | Ce qui est couvert | Ce qui ne l'est **pas** | État |
|---|---|---|---|---|---|
| SEC-01 | `eb82226` | `tests/test_container_files.py` (`test_an_environment_file_in_a_subfolder_stays_out_of_the_build_context`) | `.dockerignore` contient `**/.env` et `**/.env.*` | Le test lit le fichier `.dockerignore`, il ne construit pas d'image : le test de clôture de `04` (`docker build` puis `test ! -e /app/deploy/local/.env`) n'est **pas exécuté**. Les motifs `*.zip`, `*.pdf`, `*.patch` suggérés par `04` n'ont pas été ajoutés. Rotation des secrets de toute image déjà construite et partagée : non établie (`docs/ops/ROTATION_SECRETS.md`) | **corrigé en local, non déployé** — clôture complète À VÉRIFIER |
| SEC-02 (et D-R-03, volet durée) | `50f2ec1` | `tests/test_inscription_egalisation_duree.py` (4 tests : hachage factice de même coût sur la branche « adresse connue », un seul e-mail texte par branche, hachage jamais stocké, mot de passe jamais journalisé) | La branche « adresse connue » exécute un `make_password` jeté, comme `set_password` sur la branche neuve | Aucun test ne mesure une **durée** ; le test de clôture de `04` (médiane sur ≥ 30 appels, écart < 50 ms ou ratio < 1,3) n'existe pas. La cause relevée par `04` comprend aussi trois écritures, le signal de création d'agence et l'envoi d'e-mail, que le commit n'égalise pas. Mesure d'origine : 1,45 s contre 0,05 s sur la 148 ; **à refaire après déploiement** | **partiel — corrigé en local, non déployé** ; écart de durée non démontré résorbé |
| TEST-01 | `28c5501`, `4a0292b` | `tests/test_isolation_cache.py` (7 tests : sentinelles sur cache par défaut et compteur en base, caches déclarés vidés, cache partagé jamais vidé) ; suite complète 3 853 OK | `src/test_runner.py` vide les caches en mémoire locale avant chaque test ; un cache non local n'est jamais vidé | Le test de clôture (b) de `07` (ordre `test_error_handlers` → `test_siret` → `test_acceptation_juridique`, puis `--reverse`) et (c) (retirer le `cache.clear()` de `test_siret.setUp`) n'ont pas été rejoués ; TEST-05, 06, 09 (horloge, états globaux, ordre aléatoire) ne sont pas traités | **corrigé en local (hors déploiement)** |
| UX-01 | `fad63cf` | `tests/test_gabarits_titres_et_ids.py` (`test_every_title_is_plain_text`, `test_the_organisation_page_renders_each_form_once_and_never_in_the_top_bar`) | `<title>` de `/compte/organisation/` sans HTML ; page rendue une seule fois | Rendu navigateur non vu | **corrigé en local, non déployé** |
| UX-02 | `fad63cf` | `tests/test_reacceptation_cgu.py` (`test_an_anonymous_visitor_is_sent_to_the_real_login_page_with_the_way_back`, `test_mixin_views_send_an_anonymous_visitor_to_the_same_login_page`) | `LOGIN_URL = "accounts_login"` (`src/settings.py`) ; redirection vers `/XXL-IMMO?next=…` sur la page de réacceptation et sur trois vues à mixin | Les autres vues à `@login_required` ne sont pas énumérées par ce test ; le lien 404 vu sur la 148 (`RAPPORT_INTERVENTION` §5) reste en ligne tant que `fad63cf` n'est pas déployé | **corrigé en local, non déployé** |
| UX-03 | `fad63cf` | même fichier : l'ancien test tautologique est remplacé par une assertion sur `Location` | Le test peut échouer | — | **corrigé en local, non déployé** |
| UX-04 | `fad63cf` | `tests/test_gabarits_titres_et_ids.py` (`test_no_id_attribute_appears_twice_in_a_page`) | `_confirmation.html` reçoit un préfixe : aucun `id` en double sur 3 pages (`comptes_organisation`, `accounts_mon_compte`, `comptes_evolution`) | Autres pages utilisant `_confirmation.html` non énumérées | **corrigé en local, non déployé** |
| UX-05 | `fad63cf` | même fichier | Garde sur `<title>` et unicité des `id` pour **3 pages** de comptes | `06` demandait un garde-fou sur les pages rendues en général ; 3 pages ne sont pas « les pages » | **partiel — corrigé en local, non déployé** |
| **DB-04** | aucun | — | — | `makemigrations --check --dry-run` global échoue (monkeypatch de `auth.User`, `accounts/models.py:11-16`) ; aucun commit ne le traite | **NON CORRIGÉ** |
| **DB-01** | aucun | — | — | Le grand livre n'est alimenté par aucun code de production (`01` §3) ; aucun commit | **NON CORRIGÉ** (DÉCISION ATTENDUE, `02` ARCH-D03) |

Les sources `04`, `06`, `07` n'ont pas été mises à jour après ces commits : elles décrivent encore ces constats comme ouverts (documentation en retard, voir `09` P0-09).

## 2. Constats de sécurité — SEC (`04_SECURITY_ASSESSMENT.md`)

| ID | Gravité | Statut du constat | Correction | Rapprochements |
|---|---|---|---|---|
| SEC-01 | Élevée | VÉRIFIÉ (lecture) | corrigé en local, non déployé (§1) | D-GOV-1 |
| SEC-02 | Moyenne | CONFIRMÉ (écart mesuré 1,45 s / 0,05 s) puis VÉRIFIÉ après correctif : médianes 0,853 s (adresse neuve) / 0,845 s (adresse connue), 5 essais chacune, tous 302, sur la 148 le 22/12/2026 | corrigé et déployé (`8d04ef7`) ; reste : latence SMTP réelle non égalisée | D-R-03, D-P1-03 |
| SEC-03 | Moyenne | VÉRIFIÉ (lecture) ; mesure serveur À VÉRIFIER | non corrigé | D-R-03 |
| SEC-04 | Moyenne | CONFIRMÉ | corrigé en local (`2d9650f`, CSP en rapport seul, HSTS à décider), non déployé | UX-18, `02` ARCH-D08 |
| SEC-05 | Moyenne | CONFIRMÉ | corrigé en local (`2d9650f`), non déployé | `02` ARCH-D08 |
| SEC-06 | Moyenne | CONFIRMÉ (configuration) | partiel en local (`2d9650f`) : requête et Referer retirés du journal, jetons dans le chemin toujours journalisés | `02` ARCH-D07 |
| SEC-07 | Moyenne | VÉRIFIÉ | non corrigé | D-R-10 |
| SEC-08 | Moyenne | VÉRIFIÉ (lecture) ; impact À VÉRIFIER | non corrigé | D-P1-04 |
| SEC-09 | Faible | CONFIRMÉ | non corrigé | — |
| SEC-10 | Faible | CONFIRMÉ | non corrigé | — |
| SEC-11 | Faible | VÉRIFIÉ ; service de `/media/` en production À VÉRIFIER | non corrigé | MOD-06 |
| SEC-12 | Faible | CONFIRMÉ (existence) | non corrigé | DÉCISION ATTENDUE (annuaire global ou non), `02` ARCH-D09 |
| SEC-13 | Faible | VÉRIFIÉ | non corrigé | — |
| SEC-14 | Faible | À VÉRIFIER (dernier résultat `pip-audit` du CI non consulté ; CI distante jamais démarrée, D-GOV-5) | non corrigé | D-GOV-5 |
| SEC-15 | Faible | DÉCISION ATTENDUE (serveur : données fictives uniquement ?) | non corrigé | — |
| SEC-16 | Faible | VÉRIFIÉ (risque de régression, pas de faille actuelle) | non corrigé | — |

## 3. Constats de base de données et domaine financier — DB (`05_DATABASE_ASSESSMENT.md`)

| ID | Gravité | Statut du constat | Correction | Rapprochements |
|---|---|---|---|---|
| DB-01 | CRITIQUE | CONFIRMÉ | **non corrigé** | D-FIN-3 ; `02` ARCH-D03 |
| DB-02 | HAUTE | CONFIRMÉ | non corrigé | `02` ARCH-D03 |
| DB-03 | HAUTE | CONFIRMÉ (80 CASCADE / 82 PROTECT) | non corrigé | D5 de `docs/DATA_QUALITY.md` ; `01` §3 « Cascade dangereuse » |
| DB-04 | HAUTE | VÉRIFIÉ (commande : code retour 1) | **non corrigé** | D-L3-08, D-P1-07 ; `02` ARCH-D06 |
| DB-05 | MOYENNE | CONFIRMÉ | non corrigé | D-L4-02 |
| DB-06 | MOYENNE | CONFIRMÉ (code) ; concurrence PostgreSQL À VÉRIFIER | non corrigé | — |
| DB-07 | MOYENNE | À VÉRIFIER (recette PostgreSQL 16) | non corrigé | TEST-02 |
| DB-08 | MOYENNE | CONFIRMÉ (absence d'index) ; N+1 À VÉRIFIER | non corrigé | D-PERF-3 |
| DB-09 | MOYENNE | CONFIRMÉ (code) ; concurrence À VÉRIFIER | non corrigé | — |
| DB-10 | MOYENNE | CONFIRMÉ (échantillon) / À VÉRIFIER (D8, D9 de `DATA_QUALITY.md`) | non corrigé | `02` ARCH-D09 |
| DB-11 | MOYENNE | CONFIRMÉ | non corrigé | — |
| DB-12 | non qualifiée (« À VÉRIFIER » dans la source) | À VÉRIFIER | non corrigé | TEST-02 |
| DB-13 | HAUTE | CONFIRMÉ | non corrigé | D-SAAS-4 ; `02` ARCH-D05 |
| DB-14 | MOYENNE | CONFIRMÉ | non corrigé | écarts de `01` §6 |
| DB-15 | FAIBLE | CONFIRMÉ | non corrigé | `02` ARCH-D03 |

## 4. Constats UX/UI — UX (`06_UX_UI_AUDIT.md`)

| ID | Gravité | Statut du constat | Correction | Rapprochements |
|---|---|---|---|---|
| UX-01 | Haute | CONFIRMÉ | corrigé en local, non déployé (§1) | `RAPPORT_INTERVENTION` §5 |
| UX-02 | Haute | CONFIRMÉ | corrigé en local, non déployé (§1) | `RAPPORT_INTERVENTION` §5 |
| UX-03 | Haute | CONFIRMÉ | corrigé en local, non déployé (§1) | — |
| UX-04 | Moyenne | CONFIRMÉ | corrigé en local, non déployé (§1) | — |
| UX-05 | Moyenne | CONFIRMÉ | partiel, non déployé (§1) | — |
| UX-06 | Moyenne | CONFIRMÉ (réglages) / À VÉRIFIER (en-têtes réels) | non corrigé | — |
| UX-07 | Moyenne | CONFIRMÉ | non corrigé | — |
| UX-08 | Moyenne | CONFIRMÉ | non corrigé | — |
| UX-09 | Moyenne | CONFIRMÉ | non corrigé | D-L2-04 |
| UX-10 | Moyenne | CONFIRMÉ / À VÉRIFIER | non corrigé | — |
| UX-11 | Moyenne | CONFIRMÉ (JS) / HYPOTHÈSE (serveur) | non corrigé | — |
| UX-12 | Basse | CONFIRMÉ | non corrigé | — |
| UX-13 | Basse | CONFIRMÉ | non corrigé | SEC-04 (CSP) |
| UX-14 | Basse | CONFIRMÉ ; déjà couvert par `tests/test_theme_l4.py:29` selon `06` | sans objet (duplication gardée sous test, décision de `06`) | — |
| UX-15 | Info | VÉRIFIÉ (contrastes AA, deux thèmes) | sans objet | — |
| UX-16 | Info | À VÉRIFIER (responsive : tests de source seulement) | sans objet | D-L2-06, TEST-03 |
| UX-17 | Info | À VÉRIFIER (axe/clavier de L9 : rôle gérant seulement) | sans objet | TEST-03 |
| UX-18 | Basse | CONFIRMÉ (absence de CSP) | non corrigé | SEC-04 |

## 5. Constats de test — TEST (`07_TESTING_ASSESSMENT.md`)

| ID | Gravité | Statut du constat | Correction | Rapprochements |
|---|---|---|---|---|
| TEST-01 | HAUTE | CONFIRMÉ (cause) / À VÉRIFIER (reproduction) | corrigé en local, hors déploiement (§1) | — |
| TEST-02 | HAUTE | CONFIRMÉ (absence locale) / À VÉRIFIER (CI) | non corrigé : PostgreSQL non exécuté | DB-07, DB-12, D-GOV-5 |
| TEST-03 | MOYENNE-HAUTE | DÉCISION ATTENDUE (QA-5) | non corrigé : 0 E2E | UX-16, UX-17, D-L2-06 |
| TEST-04 | MOYENNE | CONFIRMÉ (chiffres de `QA_STRATEGY.md` périmés ; couverture actuelle inconnue) | non corrigé | — |
| TEST-05 | MOYENNE | HYPOTHÈSE (bombes à retardement) / CONFIRMÉ (usage de l'horloge) | non corrigé | — |
| TEST-06 | MOYENNE-BASSE | CONFIRMÉ (cas) / À VÉRIFIER (origine) | non corrigé | — |
| TEST-07 | MOYENNE-BASSE | VÉRIFIÉ (échantillon 4 sur 68) | non corrigé | — |
| TEST-08 | MOYENNE | VÉRIFIÉ (périmètre) / À VÉRIFIER (matrice par rôle) | non corrigé | SEC-12 |
| TEST-09 | BASSE | CONFIRMÉ | non corrigé | — |
| TEST-10 | BASSE | CONFIRMÉ | non corrigé | — |
| TEST-11 | MOYENNE | DÉCISION ATTENDUE (QA-3) / BLOQUÉ (exécution distante) | non corrigé | D-GOV-2, D-GOV-5 |

## 6. Constats d'architecture et de modules (`01`, `03`)

Identifiants attribués par ce registre (§0).

| ID | Constat | Source | Gravité | Statut | Correction | Rapprochements |
|---|---|---|---|---|---|---|
| ARCH-01 | Composante fortement connexe de 14 applications ; 17 paires en cycle ; `core` à la fois fondation et agrégateur | `01` §2 points 1 à 3 | Élevée (`03` ligne `core`) | CONFIRMÉ ; DÉCISION ATTENDUE (emplacement) | non corrigé | `02` ARCH-D01 |
| ARCH-02 | Entonnoir sur `md_locative` (importé par 10 applications, en importe 7) | `01` §2 point 4 | Élevée (`03`) | CONFIRMÉ | non corrigé | `02` ARCH-D01 |
| ARCH-03 | 10 imports tardifs, contournements de cycle | `01` §2 point 5 | non qualifiée | CONFIRMÉ (fait) ; intention HYPOTHÈSE | non corrigé | `02` ARCH-D01 |
| ARCH-04 | `md_syndic` squelette (0 test, 2 modèles) et `md_transaction` coquille ; dépendance de schéma pour 3 applications ; `md_finance/models.py:57` CASCADE | `01` §1, `03` | Moyenne (`03`) | CONFIRMÉ ; DÉCISION ATTENDUE | non corrigé | D-L3-06, D-L3-07, DB-03 ; `02` ARCH-D04 |
| ARCH-05 | `md_cptable/views.py` 1 021 lignes (seul fichier > 800), CRUD recopié dans `md_cptable`, `md_finance`, `md_travaux` | `01` §3 | Faible (`03` ligne « Fichiers > 800 lignes ») | CONFIRMÉ | non corrigé | `02` ARCH-D02 |
| ARCH-06 | Pas de couches `selectors`/`policies`/`tasks` ; logique métier des vues `md_cptable` et `md_finance` | `01` §1, §3 ; `03` | Moyenne (`03`) | CONFIRMÉ (absence) / À VÉRIFIER (logique dans les vues) | non corrigé | `02` ARCH-D02 |
| ARCH-07 | `md_cptable/models.py:113` `cle_privee` en clair (décision D8) | `01` §3 | non qualifiée | CONFIRMÉ ; DÉCISION ATTENDUE (D8) | non corrigé | — |
| ARCH-08 | Écarts de `docs/ARCHITECTURE_AS_IS.md`, `ARCHITECTURE_REFERENCE.md`, `FEATURE_INVENTORY.md`, `IMPLEMENTATION_STATUS.md`, D-L3-06 avec le code | `01` §6 | Moyenne (DB-14 pour `DATA_QUALITY.md`) | CONFIRMÉ | non corrigé | DB-14 ; `09` P0-09 |
| MOD-01 | `md_etat_lieu` : 2 fichiers de tests pour un module routé ; décision de gel de `FEATURE_INVENTORY.md` périmée | `03` | Moyenne | À VÉRIFIER | non corrigé | D-R-02 |
| MOD-02 | `md_extranet` : accès par identifiant et suppression non relus ; inscription déclarée indisponible (`views.py:198`) | `03` | Moyenne | À VÉRIFIER ; DÉCISION ATTENDUE (D5) | non corrigé | — |
| MOD-03 | `comptes` : opérations destructives (départ, transfert de propriété), 4 fichiers de tests pour 1 088 lignes | `03` | Moyenne | À VÉRIFIER | non corrigé | — |
| MOD-04 | `md_travaux` : modèles sans écran à recenser avant tout gel ou suppression | `03` | Moyenne | À VÉRIFIER | non corrigé | — |
| MOD-05 | `md_conformite` : valeur légale dépendante d'une matrice validée par un juriste | `03` | Élevée | BLOQUÉ / DÉCISION | non corrigé | — |
| MOD-06 | `md_GED` : unicité de `FICHE_DOCUMENT.name`, contrôle MIME et antivirus non vérifiés | `03` | Faible | À VÉRIFIER | non corrigé | SEC-11 |

## 7. Dettes de livraison — D-* de `docs/livraison/DETTES.md`

51 dettes numérotées. Gravité = classement du rédacteur de l'index (`DETTES.md`), à valider. Statut d'origine : TODO, BLOCKED, DEFERRED, DÉCISION, PARTIEL, LEVÉE, À RÉVISER. Correspondance utilisée : TODO → CONFIRMÉ (ouverte) ; BLOCKED → BLOQUÉ ; DEFERRED → REPORTÉ ; DÉCISION → DÉCISION ATTENDUE. **Aucune dette de cette table n'est corrigée par les commits du 22/12/2026, sauf les parts indiquées.**

| ID | Gravité | Statut d'origine → statut du registre | Note du 22/12/2026 |
|---|---|---|---|
| D-P1-01 | Élevée | BLOCKED → BLOQUÉ | identifiants Google/Microsoft/Apple absents |
| D-R-01 | Élevée | TODO → CONFIRMÉ | — |
| D-R-02 | Élevée | TODO → CONFIRMÉ | — |
| D-R-03 | Élevée | PARTIEL → CONFIRMÉ (partie ouverte) | e-mail d'information sans énumération : déployé (`23d4a38`, sur `574497b`) ; volet durée : **partiel, corrigé en local, non déployé** (`50f2ec1`, §1) ; fusion sur e-mail fournisseur non vérifié et unicité annoncée par le profil : ouverts |
| D-P1-03 | Élevée | DEFERRED → REPORTÉ | rapprochement SEC-02 |
| D-P1-05 | Élevée | DEFERRED → REPORTÉ | — |
| D-P1-07 | Élevée | DEFERRED, DÉCISION → DÉCISION ATTENDUE | `02` ARCH-D06 |
| D-R-10 | Élevée | TODO → CONFIRMÉ | recoupe SEC-07, UX-18 |
| D-L3-01 | Élevée | DÉCISION → DÉCISION ATTENDUE (juriste) | — |
| D-L1-08 | Élevée | À RÉVISER | « suite complète jamais lancée » est périmé : suite complète 3 853 OK sur `4695b5d` (SQLite) ; restent PostgreSQL, couverture, CI distante (TEST-02, TEST-04, D-GOV-5) |
| D-L3-09 | Élevée | À RÉVISER | idem |
| D-L4-08 | Élevée | À RÉVISER | idem |
| D-P1-04 | Moyenne | DEFERRED → REPORTÉ | rapprochement SEC-08 |
| D-P1-06 | Moyenne | DEFERRED → REPORTÉ | — |
| D-R-04 | Moyenne | TODO (décision métier) → DÉCISION ATTENDUE | `RAPPORT_INTERVENTION` §6 point 4 |
| D-R-05 | Moyenne | TODO → CONFIRMÉ | — |
| D-R-06 | Moyenne | TODO → CONFIRMÉ | — |
| D-R-07 | Moyenne | TODO → CONFIRMÉ | — |
| D-R-09 | Moyenne | TODO → CONFIRMÉ | — |
| D-R-11 | Moyenne | TODO → CONFIRMÉ | — |
| D-L1-01 | Moyenne | BLOCKED → BLOQUÉ | moteur d'OCR absent |
| D-L1-04 | Moyenne | TODO → CONFIRMÉ | — |
| D-L1-05 | Moyenne | DÉCISION → DÉCISION ATTENDUE | — |
| D-L1-07 | Moyenne | BLOCKED → BLOQUÉ | fournisseur de modèle non configuré |
| D-L2-01 | Moyenne | DÉCISION → DÉCISION ATTENDUE | — |
| D-L2-02 | Moyenne | DÉCISION → DÉCISION ATTENDUE | — |
| D-L2-03 | Moyenne | TODO → CONFIRMÉ | — |
| D-L2-05 | Moyenne | BLOCKED → BLOQUÉ | mentions légales |
| D-L2-06 | Moyenne | TODO → CONFIRMÉ | recoupe TEST-03, UX-16 |
| D-L2-07 | Moyenne | TODO → CONFIRMÉ | — |
| D-L3-02 | Moyenne | TODO → CONFIRMÉ | — |
| D-L3-03 | Moyenne | TODO → CONFIRMÉ | — |
| D-L3-04 | Moyenne | TODO → CONFIRMÉ | — |
| D-L3-05 | Moyenne | TODO (décision de preuve) → DÉCISION ATTENDUE | — |
| D-L3-06 | Moyenne | DÉCISION → DÉCISION ATTENDUE | la source dit « un seul modèle » : le code en a deux (`01` §6) ; ARCH-04 |
| D-L3-07 | Moyenne | DÉCISION → DÉCISION ATTENDUE | ARCH-04 |
| D-L4-01 | Moyenne | TODO → CONFIRMÉ | — |
| D-L4-02 | Moyenne | TODO → CONFIRMÉ | recoupe DB-05 |
| D-L4-03 | Moyenne | TODO → CONFIRMÉ | — |
| D-L4-05 | Moyenne | TODO → CONFIRMÉ | — |
| D-R-08 | Faible | PARTIEL → CONFIRMÉ (partie ouverte) | D-R-08b (URL du portail via `reverse`, `ed5b809`) : déployé ; D-R-08a : À VÉRIFIER |
| D-L1-02 | Faible | TODO → CONFIRMÉ | — |
| D-L1-03 | Faible | TODO → CONFIRMÉ | — |
| D-L1-06 | Faible | DÉCISION prise, aucune correction → CONFIRMÉ | — |
| D-L2-04 | Faible | TODO → CONFIRMÉ | recoupe UX-09 |
| D-L2-08 | Faible | constante réglable → CONFIRMÉ | — |
| D-L3-08 | Faible | TODO → CONFIRMÉ | **recoupe DB-04, que `05` classe HAUTE** ; non corrigé |
| D-L4-04 | Faible | écart de méthode, sans correction prévue → REPORTÉ | — |
| D-L4-06 | Faible | TODO → CONFIRMÉ | — |
| D-L4-07 | Faible | non validé par locale → À VÉRIFIER | — |
| D-P1-02 | — | LEVÉE → VÉRIFIÉ | boutons présents (`2c8973a`, `tests/test_inscription_federee_boutons.py`) ; preuve contre de vrais fournisseurs : D-P1-01 |

Éléments restés sans dette numérotée dans `DETTES.md` (renvoi) : bouton « Détails » du choix de type, script `mot-de-passe-force.js` non exécuté par la suite, champs nus des 3 pages `/compte/*`, modales non mesurées, décisions sur les types de compte après inscription (`docs/livraison/avancement/P-parcours.md`, `P2-responsive.md`).

## 8. Dettes historiques — `docs/DETTES_TECHNIQUES.md` (état du 03/12/2026, non revérifié)

Le fichier d'origine est daté du 2026-12-03 ; les « propositions adoptées » y sont des **cibles**, non des validations par un professionnel. Statuts repris tels que la source les écrit ; aucun n'a été revérifié dans le code pour ce registre.

| ID | Objet (résumé) | Statut d'après la source | Rapprochements |
|---|---|---|---|
| D-FIN-1 | Plan comptable et règles de clôture à valider par un expert-comptable | décision adoptée ; validation à obtenir → DÉCISION ATTENDUE / BLOQUÉ | DB-01 ; `02` ARCH-D03 |
| D-FIN-2 | Fonds des propriétaires (compte mandant) | décision adoptée ; non implémenté → BLOQUÉ | DB-01 |
| D-FIN-3 | Écritures générées depuis les règlements | dépend de D-FIN-1, D-FIN-2 → BLOQUÉ | DB-01 |
| D-FIN-4 | Réouverture d'une période clôturée | extourne en place ; exception à valider | — |
| D-FIN-5 | Justificatif obligatoire lié à la GED | seuil à fixer, code à faire | — |
| D-FIN-6 | Écrans en lecture seule | résolue d'après la source | DB-01 (lecture seule non alimentée) |
| D-FIN-7 | Rapprochement bancaire, factures, devis, budgets, commissions, dépôts | non modélisés | — |
| D-FIN-8 | Cumul antérieur au journal | jeu de reprise nécessaire | — |
| D-FIN-9 | Verrou d'agence sur `ouvrir_periode` | résolue d'après la source | — |
| D-PERF-1 | Pagination des autres listes | partiel | — |
| D-PERF-2 | Mesure de performance, volume trop petit | partiel | DB-08 |
| D-PERF-3 | Index après `EXPLAIN` sur PostgreSQL | aucune supposition | DB-08 |
| D-SAAS-1 | Prestataire de paiement | interface et fournisseurs manuel/signé ; aucun fournisseur réel → BLOQUÉ | INV-13 |
| D-SAAS-2 | Plan des agences existantes, essai de 45 jours | résolue pour le code d'après la source | — |
| D-SAAS-3 | Traces et collecte centralisée | décision adoptée ; à mettre en œuvre | `02` ARCH-D07 |
| D-SAAS-4 | RPO/RTO, sauvegarde hors site | décision adoptée ; automatisation à faire | DB-13 ; `02` ARCH-D05 |
| D-SAAS-5 | Procédures d'incident | brouillon ; validation de l'exploitant à obtenir | — |
| D-SAAS-6 | Export et suppression à la résiliation | code et validation juridique à faire | — |
| D-SAAS-7 | Quotas seulement sur les utilisateurs | à brancher avec les plans réels | — |
| D-SAAS-8 | Une requête d'abonnement par écran | à mesurer sur PostgreSQL | — |
| D-SAAS-9 | Métriques par processus | agrégation côté collecteur | — |
| D-SAAS-10 à D-SAAS-12 | Quota sous verrou, `/readyz/`, masquage des secrets | résolues d'après la source | — |
| D-IAM-3 | Propriété par compte et non par agence | ouverte, décision requise → DÉCISION ATTENDUE | DB-10 ; `02` ARCH-D09 |
| D-IAM-8 | Biens et types de bail propres à l'agence | fermée le 2026-12-21 d'après la source | — |
| D-QA-1 à D-QA-3 | Preuves de verrous, pannes de base | partiel (D-QA-1, D-QA-3) | TEST-02 |
| D-GOV-1 | **Secrets de l'historique Git non révoqués** | action humaine, non faite → DÉCISION ATTENDUE | SEC-01 ; `09` P0-03 |
| D-GOV-2 | Protection de la branche `master` | non appliquée, après D-GOV-5 | TEST-11 |
| D-GOV-3 | Cadre IA à signer ; décisions « zéro saisie » | décisions et signatures humaines → DÉCISION ATTENDUE | `09` P4 |
| D-GOV-4 | Chantiers différés (UI-2, AUTO-2, LIFE-2, IAM-2 à IAM-8, PIG-3 à PIG-6, QA-2 à QA-6) | planifiés, non commencés → REPORTÉ | — |
| D-GOV-5 | **CI GitHub jamais démarrée** (`startup_failure`) | action de l'administrateur du dépôt → BLOQUÉ | TEST-02, TEST-11 |
| D-REV-1 | Revue indépendante | réalisée ; constats 1, 2, 3, 4, 7 corrigés d'après la source | — |

## 9. Bilan chiffré (comptage des lignes du registre)

| Série | Lignes | Corrigées en local (test nommé) | Partielles | Non corrigées / sans objet | Dont constats « info » |
|---|---|---|---|---|---|
| SEC | 16 | 1 (SEC-01) | 1 (SEC-02) | 14 | 0 |
| UX | 18 | 4 (UX-01 à UX-04) | 1 (UX-05) | 13 (dont UX-14 sans objet) | 3 (UX-15 à UX-17) |
| DB | 15 | 0 | 0 | 15 | 0 |
| TEST | 11 | 1 (TEST-01) | 0 | 10 | 0 |
| ARCH + MOD | 8 + 6 = 14 | 0 | 0 | 14 | 0 |
| D-* de livraison | 51 | 0 | 2 (D-R-03, D-R-08) | 49 (dont D-P1-02 levée, 3 « à réviser ») | 0 |
| **Total (hors §8)** | **125** | **6** | **4** | **115** | 3 |

Sur les 6 corrections : **0 déployée** (5 « non déployées » + TEST-01 hors déploiement). Les 8 dettes historiques « résolues d'après la source » de `docs/DETTES_TECHNIQUES.md` ne sont pas comptées (non revérifiées). Ces totaux comptent des **lignes**, non un effort : une ligne DB-01 et une ligne UX-14 pèsent autant.

## 10. Ce que ce registre ne dit pas

- Il ne classe pas les dettes par coût : aucune estimation de coût n'existe dans les sources d'audit (`DETTES.md` renvoie le coût aux fichiers sources).
- Il ne tient pas pour « corrigé » ce qui n'a pas de test (cas SEC-01 pour le build réel, SEC-02 pour la durée).
- Les statuts « À VÉRIFIER » restent tels qu'écrits dans les audits ; aucune exécution (PostgreSQL, navigateur, CI distante, couverture) n'a eu lieu pour ce registre.
