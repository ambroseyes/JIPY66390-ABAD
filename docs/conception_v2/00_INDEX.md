> **Importé le 22/12/2026 ; décrit le dépôt au commit 4de350a ; ce qui a changé depuis est tracé dans `docs/transformation/MASTER_PROGRESS.md` et `docs/livraison/AVANCEMENT.md`.** Écarts mesurés : `ECARTS_DEPUIS_LE_DOSSIER.md` ; rapprochement avec la transformation : `RAPPROCHEMENT_AVEC_LA_TRANSFORMATION.md`.

# Dossier de conception XXL‑Lockimmo — v2 (vérifié sur le code)

**Dépôt analysé** : `JIPY66390-ABAD` (monolithe Django) · branche `livraison/v2-premium` · commit `4de350a`
**Date** : 22 décembre 2026 · **Auteur** : audit d'ingénierie assisté (D'Yvix)
**Statut global** : dossier de référence destiné à la refonte/consolidation. Il **remplace les synthèses `docs/*.md` datées du 24–26 novembre 2026** là où elles décrivent l'état du code, et **réutilise** les 16 ADR et les 13 notes `docs/architecture/` encore valides.

> Ce dossier ne part pas de zéro : XXL‑Lockimmo est une base Django substantielle et déjà avancée (≈ 27 900 lignes applicatives, ~3 830 tests, 19 applications, 102 tables). L'objectif est de **décrire exactement ce qui existe**, puis de poser la cible et les innovations **par extraction incrémentale**, sans réécriture.

---

## Comment lire ce dossier

| # | Fichier | Contenu | Pour qui |
|---|---|---|---|
| 00 | `00_INDEX.md` | Ce sommaire, la source de vérité, la légende des statuts | tous |
| 01 | `01_SYNTHESE_ET_ECARTS.md` | Résumé exécutif, décisions stratégiques, **écarts entre la doc de novembre et le code de décembre** | direction, lead |
| 02 | `02_ARCHITECTURE_AS_IS.md` | Stack réelle, arborescence, couches, middlewares, **double modèle de tenancy**, transverses | ingénierie |
| 03 | `03_CARTOGRAPHIE_MODULES.md` | Les 19 applications : rôle, modèles, routes, fonctionnalités, **maturité**, dépendances | ingénierie, produit |
| 04 | `04_MODELE_DONNEES.md` | Modèle de domaine, agrégats, **MCD/ERD (Mermaid)**, invariants, ledger immuable, machines à états | architecte, DBA |
| 05 | `05_DICTIONNAIRE_DONNEES.md` | *(généré)* Les 102 modèles, champs, types, relations, contraintes | DBA, backend |
| 06 | `06_STRUCTURE_BASE_DONNEES.md` | Vue physique : tables, PK/FK, unicités, CHECK, index, tenancy, posture migrations | DBA |
| 07 | `07_CATALOGUE_API_ENDPOINTS.md` | *(généré)* Les 223 routes par module + conception **API REST cible `/api/v1`** | backend, intégration |
| 08 | `08_INTERACTIONS_FLUX.md` | Carte des interactions inter‑modules + **flux clés** (règlement, cycle bail, EDL, relance, OCR, outbox, autonomie) | architecte |
| 09 | `09_USER_STORIES.md` | User stories par persona (gérant, collaborateur, lecture seule, portail locataire/propriétaire, admin SaaS) | produit |
| 10 | `10_USE_CASES.md` | Cas d'usage détaillés (pré/post‑conditions, flux nominal, alternatifs, exceptions) | produit, QA |
| 11 | `11_PRD.md` | Product Requirements : vision, personas, périmètre, exigences fonctionnelles & non‑fonctionnelles | produit, direction |
| 12 | `12_TRD.md` | Technical Requirements : règles d'architecture, données, sécurité, perf, API, observabilité, CI/CD, Definition of Done | ingénierie |
| 13 | `13_ARCHITECTURE_CIBLE.md` | Cible : conserver Django, finir les couches, **unifier la tenancy**, compléter finance/conformité/OCR/graphe/IA | architecte |
| 14 | `14_AMELIORATIONS_INNOVATIONS.md` | Améliorations transverses + innovations différenciantes (valeur, problème, bénéfice, garde‑fou, effort) | direction, produit |
| 15 | `15_GAP_MAP_ET_ROADMAP.md` | **Gap map** code/doc/promesse + feuille de route par jalons de maturité (P0→P4) | lead, direction |
| 16 | `16_REGISTRES.md` | Registre des risques, dette technique, décisions à confirmer | gouvernance |

Catalogues bruts : `_catalogues/relations.md` (arêtes FK/O2O/M2M générées).

---

## Source de vérité (qui fait autorité)

1. **Le code, les migrations, les tests** du dépôt `JIPY66390-ABAD` → priment sur tout document pour l'état réel.
2. **Ce dossier (v2)** → source de vérité consolidée pour la *conception* et la description de l'existant au 22/12/2026.
3. **ADR `docs/architecture/adr/` (16)** → décisions d'architecture. Celles réalisées sont signalées comme telles ici.
4. **Dépôt stratégique `xxl-lockimmo-strategie`** (hors de ce dépôt) → invariants stratégiques et `DECISION_LOG` maître. En cas de conflit sur une *décision projet*, il prime.
5. Les synthèses `docs/ARCHITECTURE_AS_IS.md`, `FEATURE_INVENTORY.md`, `02_DOMAIN_MODEL.md` (datées nov. 2026) → **obsolètes pour l'état du code** ; conservées comme historique. Voir les écarts en `01`.

**Règle** : aucune divergence n'est réconciliée en silence. Chaque écart est listé (fichier 01 et 15).

---

## Légende des statuts (reprise du projet et du diagnostic)

| Statut | Signification |
|---|---|
| **CONFIRMÉ PAR LE CODE** | Observé dans les fichiers, modèles, migrations, routes. |
| **VALIDÉ PAR LES TESTS** | Couvert par un test automatisé pertinent (positif et/ou négatif). |
| **OBSERVÉ À L'EXÉCUTION** | Comportement rapporté comme testé dans un environnement donné. |
| **DOCUMENTÉ** | Présent dans la documentation du dépôt. |
| **DÉDUIT** | Conclusion raisonnable tirée de plusieurs éléments. |
| **À VÉRIFIER** | Exige inspection, test ou décision supplémentaire. |
| **PROPOSÉ** | Amélioration/cible recommandée, non réalisée. |
| **NON DISPONIBLE / VIDE** | Absent ou non câblé (modèles sans vue, app sans route). |

> « Route HTTP disponible » ≠ « parcours métier fonctionnel ». « Code écrit » ≠ « validé ». Ces règles du `CLAUDE.md` du projet s'appliquent à tout le dossier.
