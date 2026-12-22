# 01 — Synthèse exécutive & écarts

## 1. Ce qu'est réellement XXL‑Lockimmo aujourd'hui

XXL‑Lockimmo est une **plateforme immobilière SaaS multi‑agences**, monolithe modulaire **Django 6.1.3** à rendu serveur (pas de SPA dans ce dépôt), orientée marché français. **CONFIRMÉ PAR LE CODE.**

Chiffres vérifiés (branche `livraison/v2-premium`, commit `4de350a`) :

| Indicateur | Valeur | Source |
|---|---|---|
| Applications Django | **19** | `INSTALLED_APPS` |
| Tables (modèles concrets) | **102** (+4 abstraits) | AST `models.py` |
| Clés étrangères / 1‑1 / M2M | **166 / 17 / 6** | AST |
| Contraintes `UniqueConstraint` / `CheckConstraint` | **61 / 37** | AST |
| Routes applicatives | **223** (hors admin) | `urls.py` |
| Migrations | **113** | `*/migrations/` |
| Gabarits HTML | **254** | `*.html` |
| Fichiers de test | **461** | `test_*.py` |
| Lignes applicatives Python | ≈ **27 877** | diagnostic 22/12 |
| Suite de tests (commit `4446f45`) | **3 830 tests, 7 échecs, 24 ignorés** → *non verte* | diagnostic 22/12 |

La base est **réelle, mature et déjà très avancée** : gouvernance multi‑tenant (Organisation/Membre/Rôles), comptabilité en partie double immuable, cycle de vie des baux, échéancier de loyers + règlements + quittances PDF + relances, états des lieux avec photos et réserves, GED privée, conformité versionnée, abonnements SaaS, authentification OAuth/OIDC, bus d'événements (outbox) et file de tâches avec niveaux d'autonomie.

## 2. Position d'ingénierie (confirmée par le diagnostic du 22/12 et le `CLAUDE.md`)

> **Conserver le monolithe modulaire Django. Consolider, fiabiliser, puis étendre par domaines. Ne pas réécrire. Pas de microservices. Pas d'IA avant un cœur financier fiable.**

C'est la bonne lecture, et le code la justifie : le socle existe, le risque de régression d'une réécriture serait élevé, et les frontières métier ne sont pas encore assez stables pour une bascule microservices.

## 3. Décision stratégique à confirmer explicitement — monolithe Django vs cible FastAPI + Vue 3

Il existe une **ambiguïté stratégique** qu'il faut trancher par écrit, car elle conditionne toute la cible :

- Le présent dépôt `JIPY66390-ABAD` (celui que vous m'avez donné, « voilà tout le code ») **est** le monolithe Django. Son `README` historique se déclarait « remplacé par `xxl-lockimmo` (front Vue 3) + `xxl-lockimmo-backend` (API FastAPI) » (décision D11 / REQ‑DEC‑09 des docs).
- Le diagnostic du 22/12 et le `CLAUDE.md` recommandent au contraire de **capitaliser sur le monolithe Django** et de différer tout changement de pile (pas de framework frontend ni de dépendance lourde sans ADR).

**Recommandation (prioritaire, la meilleure option) :** traiter ce dépôt Django comme **le produit de référence à industrialiser maintenant**, et la piste FastAPI + Vue 3 comme une **évolution conditionnelle ultérieure** (exposition d'une API `/api/v1` d'abord — ADR‑0002 « API au premier consommateur » — qui pourra *plus tard* servir un front découplé **sans** réécriture). Réécrire en FastAPI/Vue aujourd'hui jetterait 27 900 lignes éprouvées et ~3 830 tests pour re‑livrer, au mieux, l'équivalent avec de nouvelles régressions. Ce dossier est donc rédigé pour le **monolithe Django consolidé**, avec une couche API cible qui garde la porte ouverte au découplage.

> **À valider par le responsable (décision bloquante D1/D11).** Tant qu'elle n'est pas écrite, je documente l'existant Django comme vérité et la cible Django comme recommandation ; la variante « bascule FastAPI/Vue » est signalée en `13_ARCHITECTURE_CIBLE.md §` comme chemin alternatif, plus coûteux.

## 4. Écarts entre la documentation `docs/` (24–26 nov.) et le code réel (22 déc.)

Le corpus `docs/` (≈ 10 500 lignes, ~60 fichiers) a été produit comme **analyse de planification** fin novembre, tout marqué *PROPOSÉ*. Le code a ensuite **exécuté une grande partie de la roadmap**. Beaucoup de ces documents décrivent donc un **état périmé**. C'est l'écart le plus important à corriger — exactement le piège que la mission interdisait (« ne jamais prendre les anciennes descriptions pour l'état actuel »).

| Affirmation de `docs/` (nov.) | Réalité du code (déc.) | Statut |
|---|---|---|
| « Aucune notion d'organisation, d'agence ou d'équipe ; un compte = une personne » (`ARCHITECTURE_AS_IS` §4) | `core.Organisation`, `Membre`, `RoleDefini`, `Permission`, `Invitation`, middleware `AgenceActiveMiddleware`/`RolesMiddleware`, base abstraite `RattacheAUneAgence` | **réalisé** (ADR‑0004/0005) |
| « SQLite en dur, aucune variable pour changer » | `DATABASES = database_from_env(...)`, `psycopg` 3, settings PostgreSQL + tests `test_database_settings` | **réalisé** (ADR‑0003) |
| `md_locative` « SQUELETTE : modèles seuls, aucun écran » | 24 classes, **56 routes**, baux/loyers/quittances/relances/portail/OCR de bail | **réalisé** (Phase 6/7) |
| `md_etat_lieu` « SQUELETTE, aucun écran » | 8 classes, 7 routes, pièces/photos/réserves, validation | **réalisé** |
| « 142 fichiers .py, ≈ 5 800 lignes, 78 tests » | ≈ 375 fichiers applicatifs, ≈ 27 877 lignes, ~3 830 tests | **obsolète** |
| `md_cptable` « aucune écriture comptable, debit/credit en texte » | `EcritureComptable`/`LigneEcriture` immuables, `PeriodeComptable`, extourne, CHECK débit/crédit, grand‑livre | **réalisé** (partiellement, voir §5) |
| Audit « à ajouter » | `audit.AuditEvent` + `AuditContextMiddleware` + `Modeleimmuable`, ajout seul | **réalisé** (ADR‑0006) |
| Événements « à concevoir » | `core.EvenementMetier` + `LivraisonEvenement` (table de sortie/outbox) | **réalisé** (ADR‑0007) |
| Graphe immobilier « conception posée, suspendu » | `core/graphe.py` + routes `/XXL-IMMO/graphe/*` (recherche, bien, qualité, contexte) | **amorcé** (ADR‑0013) |
| Autonomie/tâches « conçu, différé » | `core.Tache` + `ReglageAutonomie` + routes `/taches/*`, `/maintenance/*` | **amorcé** (ADR‑0012) |
| OCR/lecture de bail « différé » | `DepotBail` + `ChampBailExtrait` (confiance, validation humaine) + routes dépôt/champs | **amorcé, sans moteur OCR** (ADR‑0016) |

**Conséquence** : les documents `ARCHITECTURE_AS_IS.md`, `FEATURE_INVENTORY.md`, `02_DOMAIN_MODEL.md`, `IMPLEMENTATION_STATUS.md` (nov.) doivent être considérés comme **historiques** ; ce dossier v2 les remplace pour l'état réel. Le fichier `IMPLEMENTATION_STATUS.md` (mis à jour 26/11) est le plus proche de la réalité mais reste à réaligner sur le commit `4446f45`/`4de350a`.

## 5. Ce qui est fragile ou manquant (priorités)

1. **Suite de tests non verte** (7 échecs, surtout état partagé cache/rate‑limit dans `test_siret.py`) → P0. Un correctif local existe mais la suite complète n'a pas été rejouée.
2. **Deux modèles de tenancy coexistent** : ancien (`FK user`) et moderne (`RattacheAUneAgence → Organisation`). Beaucoup de modèles portent **les deux**. Risque d'isolation inter‑agences non garantie partout → **P0/P1** (tests négatifs systématiques).
3. **Moteur financier** : partie double présente mais à fiabiliser et relier bout‑en‑bout (loyers ↔ écritures, rapprochement, états). `FICHE_PAIEMENT_CARTE_BANCAIRE.cle_privee` en clair → **P0 sécurité**.
4. **Hygiène de livraison** : archive non propre (secrets historiques, `.env`, SQLite, médias privés), en‑têtes HSTS/CSP absents, HTTP→HTTPS mal appliqué (Caddy) → **P0**.
5. **PostgreSQL** câblé mais recette d'exécution (verrous, contraintes, concurrence) à prouver → **P0/P1**.
6. **Modules non opérationnels** : `md_syndic` (2 modèles triviaux, non routé), `md_transaction` (0 modèle), `annonces` (accueil seul). Ne pas les commercialiser → **GELÉS**.
7. **Couche de services incomplète** : seules `core`, `abonnements`, `audit`, `profils` ont une couche `services`. Les vues grasses `md_cptable/views.py` (1 021 l.) et `md_locative/views.py` (675 l.) concentrent la logique → dette → **P1/P2**.
8. **Intégrations réelles absentes** : OCR, paiements réels, OAuth réels, e‑mails de bout en bout non prouvés → **P2/P3**.
9. **Validation juridique** : matrice de conformité = 17 brouillons non activés ; documents légaux non tous publiés → **P0 avant ouverture commerciale**.

## 6. Ce qui est déjà un atout (point de départ solide)

Discipline d'ingénierie visible et rare à ce stade : modèles **immuables** (`ModeleImmuable`) pour les journaux et ledgers, **idempotence** (clés `cle_idempotence`), **contrainte en base** (37 CHECK, 61 unicités, dont unicités *par agence*), extourne comptable (pas de modification destructive), audit en ajout seul, outbox transactionnelle, niveaux d'autonomie pour l'IA avant même l'IA. **C'est sur cette base que se construisent les innovations — pas sur une page blanche.**
