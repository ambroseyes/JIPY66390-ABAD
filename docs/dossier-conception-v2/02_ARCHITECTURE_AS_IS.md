# 02 — Architecture AS‑IS (vérifiée sur le code)

Branche `livraison/v2-premium` · commit `4de350a` · **CONFIRMÉ PAR LE CODE** sauf mention.

## 1. Pile technique réelle

| Couche | Technologie | Preuve |
|---|---|---|
| Langage / framework | Python ≥ 3.12, **Django 6.1.3**, rendu serveur (templates) | `requirements.txt`, `src/settings.py` |
| Base de données | **PostgreSQL** via `psycopg` 3.3.9 ; sélection par environnement (`database_from_env`) | `requirements.txt`, `settings.DATABASES` |
| Cache / files | **Redis** 8.2 | `requirements.txt` |
| Authentification fédérée | **Authlib** 1.9 (OAuth2/OIDC), `joserfc` | `requirements.txt`, app `identites` |
| Stockage fichiers | **django-storages** + **boto3** (S3), stockage privé hors web | `requirements.txt`, `STORAGES` |
| Génération documents | **ReportLab** (PDF : quittances, relances), **openpyxl** (export XLSX) | `requirements.txt`, routes `*.pdf`/`*.xlsx` |
| Téléphone | `django-phonenumber-field` | `requirements.txt` |
| Formulaires | `django-widget-tweaks` | `requirements.txt` |
| E‑mail | `django-templated-mail`, SMTP | `requirements.txt` |
| Static | **WhiteNoise** | `requirements.txt` |
| WSGI | **Gunicorn** | `requirements.txt` |
| Tests/dev | `moto` (mock AWS), `coverage`, `ruff` | `requirements-dev.txt` |
| Front | **Aucun framework JS** dans ce dépôt (18 fichiers JS, rendu serveur) ; le front Vue 3 est un dépôt séparé | `find *.js` |

> Dépendances **épinglées** (export `uv`), gérées par `uv.lock`. Pile sobre et cohérente : rien d'exotique, pas de surcouche inutile.

## 2. Arborescence du projet

```
JIPY66390-ABAD/
├── manage.py
├── src/                      # paquet projet : settings.py, urls.py, wsgi.py, middleware_en_tetes.py
├── core/                     # socle transverse (voir §5) — 18 classes, 29 routes
├── accounts/                 # comptes, inscription 3 profils, connexion, reset
├── identites/                # OAuth/OIDC, liaison d'identités, ré‑auth
├── comptes/                  # gestion de l'organisation (membres, transfert, invitations)
├── profils/                  # profil utilisateur (coordonnées, activité)
├── abonnements/              # SaaS : plans, quotas, cycle de vie, paiements
├── annonces/                 # page d'accueil / tableau de bord d'échéances
├── audit/                    # journal d'audit en ajout seul
├── md_reg/                   # mandats de gestion
├── md_locative/              # cœur gestion locative (baux, loyers, portail, OCR) — 24 cl., 56 routes
├── md_cptable/               # comptabilité en partie double — 10 cl., 27 routes, grand‑livre
├── md_finance/               # prêts immobiliers et échéanciers
├── md_etat_lieu/             # états des lieux (pièces, photos, réserves)
├── md_GED/                   # gestion électronique de documents (privée)
├── md_conformite/            # échéances & règles de conformité versionnées
├── md_travaux/               # sinistres, interventions, ordres de service, devis — 21 cl.
├── md_extranet/              # extranet agence (inscription désactivée)
├── md_syndic/                # copropriété — SQUELETTE (non routé)
├── md_transaction/           # transaction — VIDE (non routé)
├── docs/                     # corpus documentaire (architecture, audit, ADR, …) — voir 01 §4
├── deploy/                   # déploiement (local/demo)
├── design/, XXL-LOCKIMMO_UI_Premium_V2/   # design system, maquettes premium
└── tests/                    # tests transverses (isolation, CSRF, settings, SIRET…)
```

## 3. Montage des URLs

Racine `src/urls.py` → `admin/`, un webhook de paiement (`paiements/<code>/notification/`), puis `include()` des apps. Préfixes :

- Racine (`/`) : `abonnements`, `accounts`, `core`, `identites`, `comptes`
- `/XXL-IMMO/mon-compte/` : `profils`
- `/XXL-IMMO/` : `annonces` (accueil)
- `/XXL-IMMO/md_reg|md_finance|md_locative|md_conformite|md_cptable|md_GED|md_extranet|md_etat_lieu|md_travaux/` : modules métier
- **Non montés** : `md_syndic`, `md_transaction` (modèles présents mais aucune route → non opérationnels)

Catalogue complet : `07_CATALOGUE_API_ENDPOINTS.md`.

## 4. Couches applicatives (état réel)

Le `CLAUDE.md` vise une architecture en couches : `services` (cas d'usage), `selectors` (lectures), `policies`/`permissions` (autorisation), `validators` (règles), `tasks` (différé). **La réalisation est inégale** :

| Couche | Présente dans | Absente dans |
|---|---|---|
| `services` (module ou fichier) | `core` (riche), `abonnements`, `audit`, `profils` | les 12 apps `md_*` métier |
| `policies`/`permissions` | `core` (`permissions.py`, `politiques.py`, `autorisation.py`, `scope.py`, `roles_agence.py`) | les autres |
| `validators` | `md_GED` | — |
| `selectors` | *aucune* (lectures dans les vues) | toutes |

**Conséquence** : les apps récentes (`core`, `md_locative`, `md_cptable`, `md_etat_lieu`, `identites`, `abonnements`, `md_conformite`) appliquent des patterns modernes ; les apps héritées (`md_travaux`, `md_reg`, `md_finance`, `md_GED`, `md_extranet`) restent en **« fat view »** (logique dans `views.py`). `md_cptable/views.py` = 1 021 lignes, `md_locative/views.py` = 675 lignes. → dette structurée en `16_REGISTRES.md`.

### Convention de nommage — deux générations de code
- **Héritée** : modèles `FICHE_*` en MAJUSCULES (ex. `FICHE_CONTRAT_BAIL_locat`, `FICHE_COMPTE_COMPTABLE`), clé `user`.
- **Moderne** : modèles en PascalCase français (ex. `EcritureComptable`, `EcheanceLoyer`, `Membre`), base `RattacheAUneAgence`, immutabilité, idempotence.
La cohabitation est fonctionnelle mais nuit à la lisibilité ; une convention unique est recommandée (`13`).

## 5. Socle transverse `core` (le cœur de la plateforme)

`core` porte les capacités partagées (18 classes, 29 routes, ≈ 50 modules Python). Composants notables :

| Fichier(s) | Rôle |
|---|---|
| `models.py` | Organisation, Membre, RoleDefini, Permission, Invitation, SessionUtilisateur, EvenementMetier, LivraisonEvenement, Tache, ReglageAutonomie, DocumentJuridique, AcceptationJuridique, base abstraite `RattacheAUneAgence` |
| `middleware.py` | `AgenceActiveMiddleware` (agence active en session), `RolesMiddleware` |
| `agence_active.py`, `scope.py`, `rattachement.py` | résolution de l'agence courante, filtrage par tenant |
| `autorisation.py`, `permissions.py`, `politiques.py`, `roles_agence.py` | RBAC contextuel + rôles personnalisés (ABAC amorcé) |
| `evenements.py`, `declencheurs.py` | émission d'événements métier (outbox) |
| `taches.py`, `autonomie.py`, `machine.py`, `maintenance_taches.py` | file de tâches, niveaux d'autonomie, machines à états |
| `graphe.py`, `relations.py`, `recherche.py` | **Property graph relationnel** + recherche |
| `juridique.py`, `texte_juridique.py`, `acceptations.py`, `reacceptation.py` | documents légaux + ré‑acceptation CGU |
| `immuable.py` | base `ModeleImmuable` (interdit update/delete) |
| `observabilite.py`, `sondes.py`, `metriques.py`, `health.py`, `journalisation.py` | observabilité, `/healthz` `/readyz` `/metrics` |
| `qualite_donnees.py`, `periode.py`, `pagination.py`, `erreurs.py`, `pannes.py` | qualité, périodes, pagination, gestion d'erreurs |

## 6. Chaîne de middlewares (ordre réel)

```
core.observabilite.ObservabiliteMiddleware
core.sondes.SondesMiddleware
django.middleware.security.SecurityMiddleware
SessionMiddleware · CommonMiddleware · CsrfViewMiddleware · AuthenticationMiddleware
core.middleware.AgenceActiveMiddleware        # agence courante (tenant)
audit.middleware.AuditContextMiddleware       # contexte d'audit (acteur, requête)
MessageMiddleware
abonnements.middleware.AbonnementMiddleware    # garde d'abonnement/quota
core.middleware.RolesMiddleware                # rôles de l'utilisateur dans l'agence
core.reacceptation.ReacceptationMiddleware     # force la ré‑acceptation CGU
XFrameOptionsMiddleware
src.middleware_en_tetes.EnTetesSecuriteMiddleware   # en‑têtes sécurité (CSP/HSTS à compléter)
```

Chaîne claire : tenant → audit → abonnement → rôles → conformité CGU. **CONFIRMÉ PAR LE CODE.**

## 7. Modèle de tenancy (point d'architecture central — AS‑IS)

Deux mécanismes **coexistent**, car la plateforme a migré du « un compte = une personne » vers le « multi‑agences » :

1. **Ancien** — clé `user` (`settings.AUTH_USER_MODEL`, c.‑à‑d. `django.contrib.auth.User`, **aucun `AUTH_USER_MODEL` personnalisé**). La plupart des `FICHE_*` portent `user = ForeignKey(User)`.
2. **Moderne** — base abstraite `RattacheAUneAgence` ⇒ `organisation = ForeignKey(core.Organisation)`. L'appartenance se fait via `Membre(user, organisation, role, role_agence→RoleDefini)`.

Beaucoup de modèles récents portent **les deux** (`user` **et** `organisation`), avec des unicités `par agence` (`UniqueConstraint(Lower('designation'),'organisation')`). Mais certaines tables héritées restent **globales** (ex. `FICHE_IMMEUBLE_locat`, `FICHE_CONTACT_locat`, `FICHE_FOURNISSEUR`, `FICHE_COPROPRIETE` : un simple `name`, sans propriété). 

→ **Risque d'isolation inter‑agences** sur les tables encore globales, et **double source de vérité** (user vs organisation). Unification = chantier majeur de la cible (`13`). **CONFIRMÉ PAR LE CODE ; isolation réelle À VÉRIFIER par tests négatifs.**

## 8. Capacités transverses déjà présentes (synthèse)

| Capacité | Implémentation | ADR | Maturité |
|---|---|---|---|
| Multi‑tenant (agence) | `Organisation`, `Membre`, `AgenceActiveMiddleware` | 0004 | réalisé, isolation à prouver |
| RBAC contextuel + rôles personnalisés | `RoleDefini`, `Permission`, `politiques.py` | 0005 | réalisé |
| Audit ajout‑seul | `audit.AuditEvent`, `AuditContextMiddleware`, `ModeleImmuable` | 0006 | réalisé |
| Bus d'événements (outbox) | `EvenementMetier` + `LivraisonEvenement` | 0007 | réalisé (distribution à câbler) |
| File de tâches + niveaux d'autonomie | `Tache`, `ReglageAutonomie` | 0012 | amorcé |
| Property graph relationnel | `core/graphe.py`, routes `/graphe/*` | 0013 | amorcé |
| Machines à états (cycles de vie) | `core/machine.py`, `etats.py`, `bail.etat_cycle` | 0014 | amorcé |
| Stockage privé S3 | `STORAGES`, GED privée | 0009 | réalisé |
| Lecture assistée des baux (OCR‑ready) | `DepotBail`, `ChampBailExtrait` | 0016 | amorcé, sans moteur OCR |
| AI Gateway | interface définie, **réalisation différée** | 0012 | non réalisé |
| Observabilité | sondes, métriques, `/healthz` `/readyz` `/metrics` | — | réalisé (à enrichir : traces, logs structurés) |
| SaaS (plans/quotas/paiements) | `abonnements` | — | réalisé (paiement manuel ; fournisseurs enfichables) |
| Identités fédérées | `identites` (Authlib) | — | réalisé (fournisseurs réels à brancher) |
