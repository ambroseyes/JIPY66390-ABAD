# Rapprochement du dossier de conception v2 avec la transformation

Date : 22/12/2026 · Dépôt lu à `0b4d8d9` (branche `livraison/v2-premium`).

Ce fichier relie chaque risque (R), dette (DT), amélioration (AM), innovation (IN) et décision (D) du dossier (`16_REGISTRES.md`, `14_AMELIORATIONS_INNOVATIONS.md`) aux identifiants de `docs/transformation/` (SEC, DB, UX, TEST, ARCH, MOD, P0-*, CH-*, ARCH-Dnn) et aux dettes de `docs/livraison/DETTES.md` / `docs/DETTES_TECHNIQUES.md`.

Sources lues : `docs/transformation/MASTER_PROGRESS.md`, `08_TECHNICAL_DEBT_REGISTER.md`, `09_MASTER_ROADMAP.md`, `04_SECURITY_ASSESSMENT.md`, `05_DATABASE_ASSESSMENT.md`, `01_ARCHITECTURE_AS_IS.md`, `02_ARCHITECTURE_TO_BE.md`. **Ces documents s'arrêtent à `8d04ef7` / `4de350a`** : ils ne connaissent pas les six commits suivants (journaux gunicorn, SEC-03). Pour ces points, la preuve citée est le commit et le fichier de test, **non rejoués ici** (la suite n'a pas été lancée).

Règle d'état : « preuve » = commit, test nommé ou mesure que j'ai relue ; sinon « non vérifié ». Les états viennent des documents de transformation, sauf mention « mesuré ici ». Le suivi du chef (`docs/livraison/`, `docs/transformation/`) n'a pas été modifié.

## 1. Risques R1…R15

| Dossier | Intitulé | Identifiants de transformation | État réel | Preuve |
|---|---|---|---|---|
| R1 | Secrets historiquement exposés | D-GOV-1 ; CH-02 ; P0-03 ; SEC-01 (image Docker) ; CH-03 ; P0-04 | **Partiel.** SEC-01 corrigé et déployé ; rotation des secrets de l'historique **non faite** (action humaine, BLOQUÉ) | `eb82226`, `tests/test_container_files.py` ; `MASTER_PROGRESS.md` (`.env` absent de l'image reconstruite sur la 148, `8d04ef7`) ; rotation : D-GOV-1 « non faite » |
| R2 | Isolation inter-agences non prouvée | CH-15 ; P0-19 ; CH-16 ; P0-20, P0-21 ; SEC-12 ; ARCH-D09 ; DB-10 ; P1-08 ; TEST-08 | **Partiel.** Balayage automatique VERIFIED (SQLite) ; extension du balayage et fiche prestataire PLANNED | `tests/test_balayage_inter_comptes.py` ; `MASTER_PROGRESS.md` CH-15 (308 routes à paramètres, 219 sans) ; `04` §3 (121 accès par identifiant relus, aucun IDOR) ; rien sur le serveur ni sous PostgreSQL |
| R3 | Suite de tests non verte (7 échecs) | TEST-01 ; CH-07 ; P0-07 ; CH-08 ; P0-08 ; TEST-05, 06, 09 | **Corrigé pour la cause des échecs** ; instabilités résiduelles (horloge, états globaux, ordre) PLANNED | `28c5501`, `4a0292b`, `tests/test_isolation_cache.py` (7) ; suite 3 853 puis 3 878 OK, 24 ignorés (SQLite) — journaux non versionnés ; mon décompte statique : 3 715 `def test…` à `0b4d8d9` |
| R4 | `cle_privee` carte bancaire en clair | ARCH-07 ; D8 (décision) | **Non corrigé.** DÉCISION ATTENDUE (D8) | mesuré ici : `md_cptable/models.py:115`, `CharField(max_length=200)` sur `FICHE_PAIEMENT_CARTE_BANCAIRE`, identique à `4de350a` |
| R5 | PostgreSQL non recetté | TEST-02 ; DB-07 ; DB-12 ; DB-09 ; CH-13 ; P0-16, P0-17 ; ARCH-D06 | **Non corrigé.** CH-13 READY, aucune exécution sous PostgreSQL ; 19 tests de concurrence jamais exécutés | `MASTER_PROGRESS.md` §1.3 ; `07` TEST-02 |
| R6 | Moteur financier incomplet (loyers ↔ écritures) | DB-01 (CRITIQUE) ; DB-02 ; DB-03 ; DB-15 ; ARCH-D03 ; CH-22 ; CH-23 ; P1-01 à P1-04 ; D-FIN-1 à D-FIN-3 | **Non corrigé, BLOQUÉ** par la validation du plan comptable (expert-comptable) | `MASTER_PROGRESS.md` §1.5 ; `tests/test_grand_livre.py` ne couvre que le service |
| R7 | Documents légaux non publiés / matrice non validée | CH-21 ; CH-32 ; MOD-05 ; D-L3-01 ; D-L2-05 ; P2-04, P2-05 | **BLOQUÉ** (textes et validation juridique à fournir) | `MASTER_PROGRESS.md` : CGU V1.0 publiées, 5 documents sur 6 non publiés ; matrice vide, moteur fail-closed |
| R8 | Intégrations simulées (paiement, OAuth, e-mail, OCR) | CH-20 ; CH-31 ; D-P1-01 ; D-SAAS-1 ; D-L1-01 ; P3-01 à P3-04 | **BLOQUÉ** (identifiants, fournisseur, moteur OCR) | `docs/livraison/RECETTE.md` (niveaux de preuve, « simulé ») ; `MASTER_PROGRESS.md` |
| R9 | Transport et en-têtes (HSTS/CSP, HTTP→HTTPS) | SEC-04 ; SEC-05 ; UX-18 ; CH-10 ; CH-11 ; CH-12 ; P0-10 à P0-14 ; ARCH-D08 | **Partiel.** HTTP→308→HTTPS vérifié ; `no-store`, `Permissions-Policy`, CSP en rapport seul déployés ; **HSTS non actif** ; CSP bloquante non faite ; certificat auto-signé | `1a079fc` ; `2d9650f`, `tests/test_en_tetes_securite.py` (17) ; `MASTER_PROGRESS.md` (`curl -sI` sur la 148) ; mesuré ici : `DJANGO_HSTS_SECONDS: "0"` dans `deploy/local/docker-compose.yml:61` |
| R10 | Rate-limit par processus | SEC-07 ; D-R-10 ; CH-04 ; P0-06 ; SEC-03 (volet connexion) | **Non corrigé** pour SEC-07 (clé `(IP, identifiant)`, Redis/proxy non imposés hors DEBUG). SEC-03 : correction locale, voir R10bis | `04` SEC-07 |
| R10bis | *(hors dossier)* énumération de comptes par la durée de connexion | SEC-03 ; D-P1-03 ; CH-19 | **Corrigé en local, non déployé, non rejoué ici** | `1cb9b53`, merge `167b42f`, `tests/test_connexion_egalisation_duree.py` (6 méthodes) ; mesure serveur : non vérifié |
| R11 | Vues grasses, logique dispersée | ARCH-05 ; ARCH-06 ; ARCH-D02 ; P1-12 ; CH-24 | **Non corrigé** | mesuré ici : `md_cptable/views.py` 1 021 lignes, `md_locative/views.py` 675 |
| R12 | Modules gelés présentés comme disponibles | ARCH-04 ; ARCH-D04 ; CH-25 ; D-L3-06 ; D-L3-07 ; P1-13 | **Non corrigé, volontairement non développé** ; le texte « à venir » côté interface : non vérifié | mesuré ici : `md_syndic` 2 modèles, `md_transaction` 0 modèle ; aucun `urls.py` pour ces deux apps |
| R13 | Confusion de marque XXL-Lockimmo / LOCKimmo | aucun identifiant | **Non traité** dans `docs/transformation/` | recherche dans `docs/transformation/*.md` : aucune occurrence de « antériorité » ni de conflit de marque |
| R14 | Documentation périmée prise pour l'état réel | ARCH-08 ; DB-14 ; CH-09 ; P0-09 | **Partiel** : bandeaux « historique » posés par le commit qui ajoute ce fichier sur 5 documents ; réalignement ligne à ligne et test de comparaison chiffrée : non faits | `docs/ARCHITECTURE_AS_IS.md`, `FEATURE_INVENTORY.md`, `IMPLEMENTATION_STATUS.md`, `DATA_QUALITY.md`, `architecture/02_DOMAIN_MODEL.md` ; `docs/transformation/` à jour par le chef |
| R15 | Perte de données sur migration de tenancy | DB-10 ; P1-08 ; ARCH-D09 ; D-IAM-3 ; DB-11 ; DB-04 | **Non traité** (aucune migration d'unification) ; voir divergence 6 sur D3 | `08` §3, §8 |

## 2. Dette technique DT1…DT12

| Dossier | Dette | Identifiants de transformation | État réel | Preuve |
|---|---|---|---|---|
| DT1 | Vue grasse comptable | ARCH-05 ; P1-12 ; ARCH-D02 | Non corrigé (DÉCISION ATTENDUE sur le découpage) | 1 021 lignes mesurées ici |
| DT2 | Vue grasse locative | ARCH-06 ; ARCH-02 (entonnoir `md_locative`) | Non corrigé | 675 lignes mesurées ici ; `ARCH-05` ne retient que les fichiers > 800 lignes |
| DT3 | Double tenancy `user` / `organisation` | DB-10 ; ARCH-D09 ; D-IAM-3 ; P1-08 | Non corrigé (D-IAM-3 « ouverte, décision requise ») | `docs/DETTES_TECHNIQUES.md` D-IAM-3 (état du 03/12, non revérifié) |
| DT4 | Tables globales sans tenant (`md_locative`, `md_syndic`) | SEC-12 ; ARCH-D09 ; D-IAM-8 | **Partiel selon la source** : D-IAM-8 « FERMÉE (2026-12-21) » pour biens, types de bail, types de travaux, lieux ; `md_syndic` et prestataires restent globaux (SEC-12) | `docs/DETTES_TECHNIQUES.md` D-IAM-8, `tests/test_reprise_sur_base_peuplee.py` cité par la source ; non rejoué ; voir divergence 5 |
| DT5 | Typages faibles | DB-05 ; D-L4-02 ; P1-05 | Non corrigé. `duree_pret` est bien un `CharField` (mesuré ici, `md_finance/models.py:73`). `DecimalField(max_length=…)` de `md_travaux` : **non reproduit** (les `DecimalField` lus portent `max_digits`/`decimal_places`) | grep ici ; `05` DB-05 (« types sains ») ; voir divergence 7 |
| DT6 | Nommage hérité `FICHE_*` et fautes | aucun identifiant | Non traité | `noqa: N801` sur `FICHE_PAIEMENT_CARTE_BANCAIRE` (`md_cptable/models.py`) |
| DT7 | Modèles sans écran | MOD-04 | Non traité, « à recenser avant tout gel » | `08` §6 MOD-04 |
| DT8 | Couche services absente des apps `md_*` | ARCH-06 ; ARCH-D02 ; P1-12 | **Position contraire** : ARCH-D02 limite les couches aux besoins prouvés | voir divergence 2 |
| DT9 | Index insuffisants | DB-08 ; D-PERF-3 ; P1-07 | Non corrigé ; N+1 À VÉRIFIER | `08` §3 |
| DT10 | GED sans MIME/antivirus/versioning | MOD-06 ; SEC-11 ; P2-01, P2-02 | Non corrigé ; contrôle par extension seule | `04` SEC-11 |
| DT11 | Inscription extranet désactivée | MOD-02 ; D5 (décision source) | Non traité, DÉCISION ATTENDUE | `08` §6 MOD-02 |
| DT12 | Logging console non structuré | ARCH-D07 ; D-SAAS-3 ; SEC-06 ; P3-06 | **Partiel** : masquage des jetons dans trois journaux (gunicorn, `django.request`, champs JSON) ; collecte centralisée et corrélation non faites | `b94a5bb`, `dff9ab8`, `0b4d8d9` ; `tests/test_journal_gunicorn.py` (12), `tests/test_filtre_journal_chemin.py` (11) ; non rejoués ici |

## 3. Améliorations AM-1…AM-10

| Dossier | Objet | Identifiants de transformation | État réel | Preuve |
|---|---|---|---|---|
| AM-1 | Isolation inter-agences, tests négatifs | voir R2 | Partiel | voir R2 |
| AM-2 | Suite verte, fixtures isolées, exécution aléatoire | TEST-01 ; CH-07 ; CH-08 ; TEST-09 | Isolation du cache faite ; `--shuffle` jamais lancé | `28c5501`, `4a0292b` ; `07` TEST-09 |
| AM-3 | Secrets, checkout propre, scan | D-GOV-1 ; CH-01 ; CH-02 ; SEC-01 ; P0-01 à P0-04 | Partiel (SEC-01 fait ; tri des artefacts et rotation non faits) | voir R1 |
| AM-4 | HSTS/CSP/Permissions-Policy, cookies, Caddy | SEC-04 ; SEC-05 ; UX-18 ; CH-12 | Partiel (voir R9) | voir R9 |
| AM-5 | Extraire services / selectors / policies | ARCH-05 ; ARCH-06 ; ARCH-D02 | Non corrigé | voir R11 |
| AM-6 | Rate-limit partagé Redis | SEC-07 ; D-R-10 ; P0-06 | Non corrigé | `04` SEC-07 |
| AM-7 | N+1, pagination, index | DB-08 ; D-PERF-1 à D-PERF-3 ; P1-07 | Non corrigé | `08` §3, §8 |
| AM-8 | Logs structurés, correlation ID, OTel | ARCH-D07 ; D-SAAS-3 ; SEC-06 ; P3-06 | Partiel (voir DT12) | voir DT12 |
| AM-9 | Typages faibles | DB-05 | Non corrigé | voir DT5 |
| AM-10 | GED : MIME, antivirus, versioning | MOD-06 ; SEC-11 ; P2-01, P2-02 | Non corrigé | `04` SEC-11 |

## 4. Innovations IN-1…IN-8

| Dossier | Objet | Identifiants de transformation | État réel | Preuve |
|---|---|---|---|---|
| IN-1 | Moteur financier fiable | DB-01 ; DB-02 ; DB-05 ; DB-06 ; P1-01 à P1-06 ; CH-22 ; ARCH-D03 | **BLOQUÉ** (validation comptable) ; P1 « non démarrée » | `09` §3 ; `tests/test_grand_livre.py` (service seul) |
| IN-2 | Conformité et dossier de preuve | MOD-05 ; CH-32 ; D-L3-01 ; P2-04 | **BLOQUÉ** (matrice vide, moteur fail-closed) | `MASTER_PROGRESS.md` CH-32 ; 29 fichiers de tests existants cités par la source |
| IN-3 | Document Intelligence (OCR supervisé) | D-L1-01 ; CH-31 ; P2-03 ; ADR-0011, ADR-0016 | **BLOQUÉ** (aucun moteur OCR) ; saisie supervisée testée | `tests/test_pilote_ocr.py` (42) cité par `docs/livraison/AVANCEMENT.md` ; non rejoué |
| IN-4 | Property Intelligence Graph | ARCH-01, ARCH-03 (imports de `core/graphe.py`, cycle) ; CH-24 ; SEC-12 (`core/views_graphe.py:113`) | Amorcé ; aucun identifiant ne le traite comme chantier propre | `MASTER_PROGRESS.md` CH-24 ; `01` §2 |
| IN-5 | Opérations à niveaux d'autonomie | P3-05 ; ARCH-D02 | Amorcé (`core/taches.py`) ; « aucune file asynchrone » ; non planifié | `09` §5 |
| IN-6 | IA agentique métier | P4-01 à P4-03 ; D-GOV-3 ; `docs/ops/CADRE_IA.md` | **Non démarré** ; cadre IA non signé | `09` §6 |
| IN-7 | Workflow Engine léger | P3-05 ; ARCH-D02 ; ADR-0008, ADR-0014 | Non démarré ; transformation : « aucune file tant qu'aucun besoin n'est prouvé » | `09` §5 |
| IN-8 | Portail externe généralisé | MOD-02 ; D-R-01 ; D-R-04 ; D-L3-04 ; SEC-08 ; P3-04 ; CH-26 | Non corrigé ; accès externe non revérifié après émission (D-R-01, gravité élevée) | `MASTER_PROGRESS.md` §1.5 |

## 5. Décisions D1…D-MFA

| Dossier | Décision | Identifiants de transformation | État réel | Preuve |
|---|---|---|---|---|
| D1 | Django consolidé vs bascule FastAPI + Vue 3 | ADR-0001, ADR-0002 (`docs/architecture/adr/`) | **Non traitée comme décision dans `docs/transformation/`** : aucune occurrence de « FastAPI » ; la transformation suppose Django | recherche dans `docs/transformation/` ; voir divergence 1 |
| D3 | Données de production à conserver ? | D-IAM-3 ; `docs/DECISION_LOG.md` D3 (REQ-DEC-10, OUVERT) | **Contradictoire selon la source** : `DECISION_LOG.md` « OUVERT » ; `DETTES_TECHNIQUES.md` D-IAM-3 écrit « aucune donnée de production à conserver » | voir divergence 6 |
| D8 | Contenu de `cle_privee` | ARCH-07 ; décision D8 du code | DÉCISION ATTENDUE ; non corrigé | `md_cptable/models.py:115` |
| D-JUR | Validation juridique de la matrice et des documents | CH-21 ; CH-32 ; MOD-05 ; D-L3-01 ; décision humaine n° 11 | BLOQUÉ | `MASTER_PROGRESS.md` |
| D-MARQUE | Marque XXL-Lockimmo / LOCKimmo | aucun | Non traité | voir R13 |
| D-SYND | Construire syndic / transaction ? | ARCH-D04 ; CH-25 ; D-L3-06 ; D-L3-07 ; décision humaine n° 4 | DÉCISION ATTENDUE, aucun développement | `02` ARCH-D04 |
| D-HEB | Hébergement, base de production (UE, RGPD) | ARCH-D06 (PostgreSQL 16) ; ARCH-D05 (destination des sauvegardes) ; `docs/ops/CHOIX_HEBERGEMENT.md` ; décisions humaines n° 5 et 7 | Partiel : un hébergeur est « CHOISI le 26/11/2026 (Scalingo) » selon `CHOIX_HEBERGEMENT.md` ; la 148 est le serveur de recette ; coût et destination de sauvegarde ouverts | `docs/ops/CHOIX_HEBERGEMENT.md` en-tête ; voir divergence 8 |
| D-MFA | MFA pour accès sensibles | SEC-13 (Faible) | Non traité ; aucune occurrence `totp`, `two_factor`, `otp` ou `mfa` dans `accounts`, `comptes`, `core`, `src`, `identites`, `profils` (mesuré ici) | `04` SEC-13 ; grep ici |

## Divergences à arbitrer

Aucune n'est tranchée ici.

1. **Cible technique (D1).** Le dossier (`01` §3) pose « Django consolidé » comme décision à confirmer ; `docs/transformation/` n'en parle pas et agit comme si elle était acquise. À arbitrer : la confirmer par écrit ou la rouvrir.
2. **Couche de services (DT8, AM-5, `15` P1) contre ARCH-D02.** Le dossier demande de généraliser le pattern `core` aux 12 apps `md_*` ; ARCH-D02 limite les couches `services/selectors/policies` aux cas où un besoin est prouvé et demande d'amender la cible `docs/ARCHITECTURE_TO_BE.md:12`.
3. **Priorité du rate-limit partagé (R10, AM-6).** Dossier : P1. Transformation : P0-06 (production : Redis et proxy TLS imposés hors DEBUG). De plus, ADR-0008 « pas de Redis/Celery sans besoin » est cité par le dossier (IN-7) comme garde-fou.
4. **Gravité de `cle_privee` (R4) et du second facteur (D-MFA).** Dossier : R4 « critique », P0 ; D-MFA P1. Transformation : ARCH-07 « non qualifiée », DÉCISION ATTENDUE ; SEC-13 « Faible ».
5. **Tables globales de `md_locative` (DT4, AM-1).** Dossier : tables globales, risque P0. `docs/DETTES_TECHNIQUES.md` D-IAM-8 : biens et types de bail propres à l'agence, fermée le 2026-12-21 avec reprise des données et test sur base peuplée. Je n'ai pas relu les modèles `md_locative` à ce sujet : **non vérifié** de quel côté est l'état courant.
6. **Données de production (D3, R15).** `DECISION_LOG.md` : D3 OUVERT. `DETTES_TECHNIQUES.md` D-IAM-3 : « D3 : aucune donnée de production à conserver ». Le dossier fait de D3 le premier prérequis de l'unification de la tenancy. Si D3 est « aucune donnée », R15 se simplifie ; la source de cette affirmation est datée du 03/12/2026 et n'est pas confirmée par le propriétaire dans les documents lus.
7. **Typage des montants (DT5, AM-9).** Dossier : `DecimalField(max_length=…)` dans `md_travaux`. Relevé ici : les `DecimalField` de `md_travaux` et `md_finance` lus portent `max_digits` et `decimal_places` ; `05` DB-05 les juge « types sains ». Seul `md_finance.duree_pret` (`CharField`) est confirmé comme faible. Le point du dossier n'est pas reproduit.
8. **Hébergement (D-HEB).** Dossier : décision ouverte (PostgreSQL UE, environ 300 €/mois). `CHOIX_HEBERGEMENT.md` : hébergeur choisi le 26/11/2026, « reste de la décision ouvert » ; `MASTER_PROGRESS.md` décision n° 7 : destination de sauvegarde, clé de chiffrement et coût ouverts. Le périmètre exact de ce qui est décidé n'est pas établi.
9. **État de la suite de tests (R3, AM-2).** Dossier : « non verte, 7 échecs » (suite sur `4446f45`). Transformation : suite verte sur `4695b5d` (3 853) et `8d04ef7` (3 878), SQLite seulement, journaux non versionnés. Les deux sont exacts pour leur commit ; le dossier ne doit plus être cité pour l'état courant.
10. **Statut de la correction de SEC-03 et SEC-06.** `08` et `09` les disent non corrigé / partiel ; les commits `1cb9b53`, `b94a5bb`, `dff9ab8`, `0b4d8d9` (postérieurs à ces documents) les couvrent en local avec tests. Les registres de transformation sont à mettre à jour par le chef ; non fait ici (consigne).
11. **Vocabulaire des identifiants.** Le dossier numérote R, DT, AM, IN, D ; la transformation numérote SEC, DB, UX, TEST, ARCH, MOD, P0-P4, CH, ARCH-D. Aucune table d'équivalence n'existait ; celle-ci en tient lieu, mais plusieurs lignes sont des rapprochements de sujet, non des identités (colonne « Identifiants de transformation »).
12. **Décompte de dettes.** Dossier : 12 dettes, 15 risques. Transformation : 125 lignes numérotées (`08` §9). Les deux listes ne se recouvrent pas ; 3 lignes du dossier (R13, D-MARQUE, DT6) n'ont aucun identifiant équivalent ; D1 n'a que les ADR.
