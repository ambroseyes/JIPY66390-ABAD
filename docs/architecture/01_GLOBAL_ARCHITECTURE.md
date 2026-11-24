# 01 — Architecture globale cible

Date : 24 novembre 2026 · Statut : **PROPOSÉ** (aucune décision n'est prise ni réalisée) · Mission 2 : aucun code modifié.
Base factuelle : `docs/audit/` (état réel) et `docs/ARCHITECTURE_AS_IS.md`. Cadre : CLAUDE.md du projet (Django seule base, monolithe modulaire, 6 h par semaine, 300 € par mois, gel de MOD-05 et MOD-07).
Chaque décision renvoie à un ADR (`adr/`). Règle : **ne remplacer une technologie que si un bénéfice réel est démontré.**

## 1. Évaluation des technologies demandées

| Technologie | Décision | Justification tirée de l'audit | Déclencheur de réévaluation | ADR |
|---|---|---|---|---|
| **Django** | **CONSERVER** | 6.1.3, rendu serveur, 78 tests, GED et mandats déjà migrés ; aucune raison de changer | — | 0001 |
| **Django REST Framework** | **DIFFÉRER** | aucun consommateur d'API aujourd'hui (rendu serveur) ; l'ajouter maintenant crée une seconde surface d'attaque à sécuriser sans usage | premier consommateur : portail propriétaire ou locataire, application mobile, intégration tierce | 0002 |
| **PostgreSQL** | **ADOPTER** (UE) | SQLite en dur, inadapté au multi-utilisateur : pas de concurrence d'écriture sérieuse, pas de sauvegarde à chaud, pas de contraintes avancées (partielles, d'exclusion), pas de recherche plein texte ; conversion de types financiers à faire | décision D4 (hébergement) | 0003 |
| **Redis** | **DIFFÉRER** | aucun besoin mesuré (cache, file, sessions) à l'échelle d'une petite agence | latence mesurée sur des pages, ou premier traitement asynchrone réel | 0008 |
| **Celery** | **REJETER pour l'instant** | les besoins identifiés (échéances, relances) sont périodiques et se règlent par des commandes de gestion planifiées par le système ; Celery ajoute un courtier, des travailleurs et de la supervision | tâches longues déclenchées par l'utilisateur (OCR, exports volumineux), ou volume qui dépasse un planificateur simple | 0008 |
| **Stockage objet compatible S3** | **ADOPTER à l'hébergement** | la GED a déjà un stockage privé local ; en production il faut un stockage durable, chiffré, avec liens temporaires | décision D4 | 0009 |
| **Moteur de recherche dédié** | **REJETER pour l'instant** | échelle PME ; PostgreSQL (recherche plein texte et `pg_trgm`) suffit pour mandats, personnes, biens, documents | recherche transversale lente mesurée au-delà de plusieurs centaines de milliers de lignes | 0010 |
| **Moteur OCR** | **DIFFÉRER** | aucune donnée de document à exploiter tant que la GED n'est pas en usage réel | GED en production ; besoin d'extraction confirmé par les entretiens | 0011 |
| **Workflows** | **ADOPTER, version légère** | des états métier explicites et un journal valent mieux qu'un moteur générique ; le cycle de vie existe déjà en partie (mandat, projet de mandat) | — | 0014 |
| **Événements métier** | **ADOPTER, en processus** | découple les modules sans courtier ; table de sortie transactionnelle pour la fiabilité | besoin de livraison vers l'extérieur ou de traitement distribué | 0007 |
| **AI Gateway** | **PRÉVOIR l'interface, DIFFÉRER la réalisation** | aucune donnée à exploiter, invariant stratégique (« moteur de données différé ») | MOD-00 en production chez un pilote et données propres | 0012 |
| **Frontend moderne (application monopage)** | **REJETER** | le rendu serveur est cohérent avec la cible (agences peu techniques, simple à déployer) ; l'interface existante est à unifier, pas à réécrire | une API publique existe et un usage interactif lourd est démontré | 0015 |
| **PWA** | **DIFFÉRER** | utile pour le terrain (techniciens, états des lieux) mais dépend d'une API et d'un usage confirmé | API v1 en production et besoin terrain confirmé | 0015 |
| **API REST** | **ADOPTER progressivement** sous `/api/v1` | seulement quand un consommateur existe ; conventions fixées dès maintenant (cf. `04_API_ARCHITECTURE.md`) | premier consommateur | 0002 |
| **Webhooks** | **DIFFÉRER** | dépendent de la table d'événements et d'un client externe | premier abonné | 0007 |
| **Graphe dédié (Neo4j)** | **REJETER** | les relations immobilières se modélisent en relationnel ; PostgreSQL couvre les parcours de la mission « graphe » | requêtes de parcours profondes, mesurées et non servies par le relationnel | 0013 |

Coût : tout ce qui est « ADOPTER » tient dans le plafond de 300 € par mois **sous réserve de chiffrage** de l'hébergement (décision D4) ; rien n'est chiffré ici pour ne pas inventer de prix.

## 2. Vue d'ensemble

```mermaid
flowchart TB
    subgraph Clients
        NAV[Navigateur - rendu serveur]
        FUT[PWA / portail / intégrations - futurs]
    end

    subgraph Django["Monolithe modulaire Django"]
        direction TB
        WEB[Vues et gabarits - shell unique]
        API["API REST /api/v1 - quand un consommateur existe"]
        SVC[Services métier - une couche par module]
        EVT[Événements métier - processus + table de sortie]
        AUD[Audit - ajout seul]
        IAM[Organisations - membres - rôles - périmètre]
    end

    subgraph Donnees["Données"]
        PG[(PostgreSQL - UE)]
        OBJ[(Stockage privé - objet S3 compatible)]
    end

    subgraph Exploitation
        CRON[Planificateur système - commandes de gestion]
        BKP[Sauvegardes - restauration testée]
        CI[Intégration continue]
    end

    NAV --> WEB
    FUT -.-> API
    WEB --> SVC
    API --> SVC
    SVC --> IAM
    SVC --> EVT
    SVC --> AUD
    SVC --> PG
    SVC --> OBJ
    EVT --> PG
    AUD --> PG
    CRON --> SVC
    PG --> BKP
    OBJ --> BKP
    CI --> Django
```

## 3. Modules : regroupement pour éviter la redondance

Les 22 modules de la mission sont regroupés en **13 applications Django**. Un module n'est créé que s'il porte des règles et des données distinctes.

| Application cible | Modules de la mission regroupés | Existant à reprendre | Statut |
|---|---|---|---|
| `iam` | Identity & Access Management · Organization & Tenant Management | `accounts` (profils, inscription, connexion) | Fondations |
| `audit` | Audit & Compliance (journal) | — | Fondations |
| `compliance` | (conformité MOD-00 : règles datées, échéances, preuves) | — | conditionnel (entretiens) |
| `portfolio` | Property Core · Property Portfolio | partie de `md_locative` (immeuble, bien) | conditionnel |
| `parties` | Owners & Stakeholders · CRM | `FICHE_PROPRIETAIRE_locat` et assimilés | conditionnel |
| `leasing` | Lease Management · Rental Operations | `md_locative` (modèles), `md_reg` (mandats) | conditionnel |
| `finance` | Financial Management · Accounting | `md_cptable`, `md_finance` | à corriger puis conditionnel |
| `maintenance` | Property Maintenance · Work Management | `md_travaux` | conditionnel |
| `syndic` | Condominium Management | `md_syndic` | **gelé** |
| `transactions` | Property Transactions | `md_transaction` | **gelé** |
| `documents` | Document Intelligence (GED d'abord, extraction ensuite) | `md_GED` | conserver |
| `communications` | Communications · Notifications | e-mails de l'extranet | conditionnel |
| `automation` | Workflow Engine · Automation Engine | — | conditionnel |
| `ai` | AI Services (passerelle) | — | différé |
| `analytics` | Analytics (tableaux de bord) | `annonces/home.py` | conserver, étendre plus tard |

Règles de regroupement : « Property Core » et « Property Portfolio » partagent le même agrégat (le bien et son rattachement) ; « Financial Management » et « Accounting » partagent le même registre d'écritures ; « Workflow Engine » et « Automation Engine » partagent le même moteur d'états et d'actions ; « Communications » et « Notifications » partagent les canaux. Les séparer créerait des modules qui s'appellent mutuellement.

## 4. Dépendances entre modules

Règle : **les dépendances ne vont que vers le bas** ; une couche haute réagit aux couches basses par **événements**, jamais par import circulaire. Cela supprime le cycle actuel `md_locative` ↔ `md_extranet`.

```mermaid
flowchart BT
    subgraph L0["L0 Fondation"]
        iam[iam]
        audit[audit]
    end
    subgraph L1["L1 Référentiels"]
        portfolio[portfolio]
        parties[parties]
        documents[documents]
    end
    subgraph L2["L2 Métiers"]
        leasing[leasing]
        maintenance[maintenance]
        syndic[syndic - gelé]
        compliance[compliance]
    end
    subgraph L3["L3 Finance"]
        finance[finance]
    end
    subgraph L4["L4 Orchestration"]
        automation[automation]
        communications[communications]
        analytics[analytics]
        ai[ai - différé]
    end

    portfolio --> iam
    parties --> iam
    documents --> iam
    documents --> audit
    leasing --> portfolio
    leasing --> parties
    leasing --> documents
    maintenance --> portfolio
    maintenance --> parties
    maintenance --> documents
    compliance --> documents
    compliance --> leasing
    syndic --> portfolio
    syndic --> parties
    finance --> leasing
    finance --> maintenance
    automation --> finance
    automation --> compliance
    communications --> parties
    analytics --> finance
    ai --> automation
```

Contrôle prévu : un test d'architecture qui échoue si un module importe un module de couche supérieure (cf. `07_MIGRATION_STRATEGY.md`).

## 5. Principes structurants

1. **Une couche `services` par module** ; les vues restent fines ; les formulaires ne portent que la saisie.
2. **Une seule source de vérité par information** (cf. `02_DOMAIN_MODEL.md` §4).
3. **Aucun accès aux données sans périmètre** : le périmètre d'organisation est appliqué par le code d'accès aux données, pas par la mémoire du développeur (`03_SECURITY_ARCHITECTURE.md`).
4. **Évolution sans refonte** : un module peut devenir un service autonome plus tard car il n'est joignable que par ses services et ses événements, jamais par des requêtes directes dans ses tables (`07_MIGRATION_STRATEGY.md` §6).
