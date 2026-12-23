# 16 — Registres (risques, dette technique, décisions)

## 1. Registre des risques

| # | Risque | Prob./Impact | Priorité | Réduction |
|---|---|---|---|---|
| R1 | Secrets historiquement exposés (git/archive/`.env`) | élevée / critique | P0 | rotation + révocation + checkout propre + scan ; rotation ≠ nettoyage git |
| R2 | Isolation inter‑agences non prouvée (tables globales) | à confirmer / critique | P0 | rattacher à `organisation`, tests négatifs d'accès |
| R3 | Suite de tests non verte (7 échecs) | confirmé / élevé | P0 | fixtures isolées, namespace cache, exécution aléatoire, relance complète |
| R4 | `cle_privee` carte bancaire en clair | confirmé / critique | P0 | chiffrer ou retirer (D8) |
| R5 | PostgreSQL non recetté (verrous, concurrence) | confirmé / élevé | P0/P1 | recette + tests de concurrence sur ledgers |
| R6 | Moteur financier incomplet (liaison loyers↔écritures) | confirmé / élevé | P1 | conception + validation métier |
| R7 | Documents légaux non publiés / matrice non validée | confirmé / élevé | P0 avant vente | rédaction + revue juridique + publication |
| R8 | Intégrations simulées (paiement/OAuth/e‑mail/OCR) | confirmé / élevé | P3 | tests avec fournisseurs réels, étiqueter les simulations |
| R9 | Transport/en‑têtes (HSTS/CSP, Caddy HTTP→HTTPS) | confirmé / moyen‑élevé | P0 | configuration + tests |
| R10 | Rate‑limit par processus | confirmé / moyen | P1 | backend partagé Redis |
| R11 | Vues grasses / logique dispersée | confirmé / moyen | P1/P2 | extraction services par caractérisation |
| R12 | Modules gelés présentés comme disponibles (syndic/transaction) | risque commercial / élevé | P0 marketing | exclure des promesses, afficher « à venir » |
| R13 | Confusion de marque « XXL‑Lockimmo » / « LOCKimmo » | à instruire / élevé | P0 juridique | recherche d'antériorité |
| R14 | Documentation `docs/` périmée prise pour l'état réel | confirmé / moyen | P1 | marquer historique, pointer vers ce dossier v2 |
| R15 | Perte de données sur migration de tenancy | potentiel / critique | P0/P1 | établir D3, copie jetable, réversibilité |

## 2. Registre de dette technique

| # | Dette | Localisation | Effort | Remède |
|---|---|---|---|---|
| DT1 | Vue grasse comptable (1 021 l.) | `md_cptable/views.py` | L | extraire services/selectors |
| DT2 | Vue grasse locative (675 l.) | `md_locative/views.py` | L | idem |
| DT3 | Double tenancy `user`/`organisation` | transverse | L | unifier vers `organisation` (C1) |
| DT4 | Tables globales sans tenant | `md_locative`, `md_syndic` | M | rattacher + migration |
| DT5 | Typages faibles | `md_finance.duree_pret`, montants `md_travaux` (`DecimalField(max_length=…)`) | M | migrer vers types corrects |
| DT6 | Nommage hérité `FICHE_*` MAJUSCULES + fautes (`desigantion`, `adress`, `iscription`) | legacy | M | convention unique, renommage par étapes (migrations) |
| DT7 | Modèles sans écran | `md_travaux` (plusieurs), `md_locative` (10+), `md_syndic` | M | router ou retirer explicitement |
| DT8 | Couche services absente dans les apps `md_*` métier | 12 apps | L | généraliser le pattern `core` |
| DT9 | Index insuffisants sur volumes | loyers, écritures, documents | S‑M | ajouter + mesurer |
| DT10 | GED sans MIME/antivirus/versioning | `md_GED` | M | compléter `validators` |
| DT11 | Inscription extranet désactivée (sécurité) | `md_extranet` | M | reconcevoir via jetons (`AccesExterne`) |
| DT12 | Logging console (non structuré) | `src/settings` | S‑M | logs structurés + correlation ID |

## 3. Décisions à confirmer par le responsable

| # | Décision | Recommandation | Bloque |
|---|---|---|---|
| **D1** | Cible : **Django consolidé** maintenant vs bascule FastAPI/Vue | Django consolidé ; API `/api/v1` d'abord ; découplage front ensuite | cadre de toute la cible |
| **D3** | Existe‑t‑il des **données de production** à conserver ? | établir en premier ; sinon migration de tenancy simplifiée | C1, migrations |
| **D8** | Contenu réel de `cle_privee` carte ? | chiffrer/retirer d'office ; vérifier l'historique | P0 sécurité |
| **D‑JUR** | Validation juridique de la matrice de conformité et des documents contractuels | requise avant mise en service / vente | P0 vente, P2 |
| **D‑MARQUE** | Marque « XXL‑Lockimmo » (proximité LOCKimmo) | recherche d'antériorité (classes, territoires, domaines) | décision de marque |
| **D‑SYND** | Construire syndic/transaction ? | non sans validation produit + entretiens | roadmap |
| **D‑HEB** | Hébergement/base de production (UE, RGPD, ~300 €/mois) | PostgreSQL UE ; chiffrer avant de choisir | P4 déploiement |
| **D‑MFA** | MFA pour accès sensibles | activer selon niveau de risque | P1 sécurité |

## 4. Rappels de gouvernance (invariants de travail)
- Le **code/tests/environnement** priment sur les documents anciens ; signaler toute divergence (ne pas réconcilier en silence).
- Pas de `DONE` sans **preuve vérifiable** par un tiers.
- Aucune modification de données réelles, migration, déploiement, push ou merge sans **autorisation explicite**.
- Pas de dépendance lourde / framework / microservice sans **ADR**.
- Préserver le travail existant ; **extraction incrémentale**, jamais réécriture globale.
