# 13 — Architecture cible (consolidation, sans réécriture)

Principe directeur : **capitaliser, pas repartir de zéro.** On conserve le monolithe modulaire Django et on **finit** ce qui est amorcé, par extractions incrémentales couvertes par des tests de caractérisation.

## 1. Vue d'ensemble cible

```mermaid
flowchart LR
    subgraph Presentation
      TPL[Templates serveur + design system]
      API[API /api/v1 + OpenAPI]
    end
    subgraph Application
      VIEW[Vues = orchestration HTTP]
      SRV[services: cas d'usage + transactions]
      POL[policies/permissions: RBAC+ABAC]
      SEL[selectors: lectures]
      VAL[validators]
    end
    subgraph Domaine
      DOM[Modèles + invariants + machines à états + ledgers immuables]
      EVT[Événements métier / outbox]
    end
    subgraph Infrastructure
      PG[(PostgreSQL)]
      REDIS[(Redis: cache, throttle, file)]
      S3[(Stockage privé S3)]
      WRK[Worker: outbox + tâches + autonomie]
      OBS[Observabilité: logs struct., métriques, traces]
      GW[AI Gateway: identité, droits, budget, journal, arrêt]
    end
    TPL-->VIEW
    API-->VIEW
    VIEW-->SRV-->POL
    SRV-->SEL
    SRV-->VAL
    SRV-->DOM-->PG
    SRV-->EVT-->WRK
    WRK-->GW
    DOM-->S3
    VIEW-->REDIS
```

## 2. Chantiers d'architecture (par priorité)

### C1 — Unifier la tenancy (P0/P1, le plus structurant)
- **Cible** : une seule frontière de tenant = `Organisation` (ADR‑0004). `user` conservé comme *acteur*, plus comme *propriétaire de données*.
- **Étapes** : (1) rattacher à `organisation` les tables globales (`FICHE_IMMEUBLE_locat`, `FICHE_CONTACT_locat`, `FICHE_FOURNISSEUR`, `FICHE_LOCATION_locat`, `FICHE_COPROPRIETE`) ; (2) ajouter des **tests négatifs** d'accès inter‑agences sur chaque liste/détail/formulaire ; (3) migrer les filtres `user` résiduels vers `organisation` ; (4) retirer la double colonne quand sûr. Bloqué par **D3** (données de production ?).

### C2 — Généraliser la couche services (P1/P2)
- Extraire la logique des vues grasses vers `services`/`selectors`/`policies`/`validators`, **module par module**, en commençant par `md_cptable` et `md_locative`, chacune précédée de tests de caractérisation (capturer le comportement avant de refactorer). Modèle de référence : `core`.

### C3 — Fiabiliser le moteur financier (P1)
- Domaine comptable autonome : garantir Σ débits = Σ crédits au niveau service ; relier **loyers ↔ écritures** (chaque règlement produit une écriture) ; balance, grand‑livre, rapprochements ; séparer trésorerie / comptabilité / rentabilité / fiscalité. Montants `Decimal`, devises ISO 4217, arrondi explicite. Sécuriser `cle_privee` (P0).

### C4 — Chaîne documentaire & conformité (P2)
- Finir `DepotBail`/`ChampBailExtrait` : ingestion → format → antivirus → prétraitement → OCR → extraction → score de confiance → **validation humaine** → GED (ADR‑0011/0016). Moteur de conformité **fail‑closed** branché sur une matrice **validée par un juriste**, séparée par juridiction.

### C5 — Événements, tâches & autonomie (P2/P3)
- Câbler/éprouver le **worker** de distribution de l'outbox (`EvenementMetier`→`LivraisonEvenement`), la file de tâches (`Tache`) avec Transactional Outbox, idempotence, tentatives bornées, dead‑letter/revue manuelle. Ne pas empiler Celery/microservices tant que le besoin ne le justifie pas (ADR‑0008).

### C6 — AI Gateway (P4, après fiabilité financière)
- Réaliser l'interface déjà définie (ADR‑0012) : identité d'agent, droits, outils autorisés, journalisation, budget/quota, politique de données, validation humaine, arrêt. **Aucun accès global implicite.** Les agents métier (Property/Lease/Finance/Compliance/Document/Maintenance/Reporting/Executive) passent tous par cette passerelle.

### C7 — API `/api/v1` (P2/P3)
- Exposer progressivement les cas d'usage en REST versionné (OpenAPI, scopes, webhooks signés). C'est **le** préalable technique à tout front découplé (Vue 3) ultérieur — sans réécrire le domaine.

### C8 — Observabilité & exploitation (P0/P1)
- Logs structurés + correlation ID, métriques/traces (OpenTelemetry), sauvegardes restaurables prouvées, rollback, gestion d'erreurs des intégrations.

## 3. Property Intelligence Graph (ADR‑0013) — compléter l'amorce
`core/graphe.py` + routes `/graphe/*` existent. Cible : graphe **relationnel** (PostgreSQL + tables d'association + vues de lecture) reliant biens, immeubles, lots, propriétaires, locataires, baux, équipements, documents, paiements, travaux, obligations, événements. **Garde‑fou** : liens gouvernés par le modèle métier, jamais créés librement par l'IA. Pas de moteur de graphe dédié au démarrage.

## 4. Ce qu'on NE fait PAS
- Pas de réécriture globale (le socle existe, risque de régression).
- Pas de microservices maintenant (frontières pas assez stables, coût d'exploitation).
- Pas de bascule FastAPI/Vue en « big bang ».
- Pas d'IA avant un cœur financier fiable.

## 5. Chemin alternatif — bascule FastAPI + Vue 3 (si décision D1 contraire)
Si le responsable confirme la cible « API FastAPI + front Vue 3 » :
- **Ne pas** jeter le domaine Django. Séquence recommandée : (1) figer `/api/v1` sur Django (C7) ; (2) construire le front Vue 3 contre cette API ; (3) migrer les endpoints les plus sollicités vers FastAPI **strangler‑fig**, un domaine à la fois, en gardant les invariants (ledgers immuables, idempotence, contraintes) ; (4) ne retirer un module Django qu'une fois son équivalent prouvé par tests E2E et recette inter‑agences.
- **Coût/risque** : élevé (re‑livrer ~27 900 lignes + ~3 830 tests), à chiffrer avant tout engagement. Recommandation maintenue : **consolider Django d'abord, découpler ensuite si besoin.**

## 6. Correspondance ADR → état
| ADR | Décision | État réel |
|---|---|---|
| 0001 monolithe modulaire | ✅ appliqué | code |
| 0002 rendu serveur, API au 1er consommateur | ⏳ API à exposer | partiel |
| 0003 PostgreSQL UE | ✅ câblé | recette à prouver |
| 0004 Organisation = tenant | ✅ appliqué | unification à finir (C1) |
| 0005 RBAC contextuel | ✅ appliqué | couverture à auditer |
| 0006 audit ajout‑seul | ✅ appliqué | — |
| 0007 événements outbox | ✅ écrit | worker à câbler (C5) |
| 0008 pas de Redis/Celery sans besoin | ✅ respecté | — |
| 0009 stockage privé S3 | ✅ appliqué | généraliser |
| 0010 recherche PostgreSQL d'abord | ⏳ | partiel |
| 0011 OCR/doc intelligence différés | ⏳ | amorce `DepotBail` |
| 0012 AI Gateway interface définie | ⏳ | non réalisé (C6) |
| 0013 graphe relationnel | ⏳ | amorce `core/graphe` |
| 0014 workflows machines à états | ✅ amorcé | `core/machine`, `etat_cycle` |
| 0015 interface rendu serveur unifié | ✅ | — |
| 0016 lecture assistée des baux | ⏳ | amorce, sans moteur |
