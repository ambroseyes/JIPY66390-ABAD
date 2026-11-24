# ADR-0011 — OCR et Document Intelligence différés

**Statut :** PROPOSÉ · **Date :** 2026-11-24 · **Liens :** `docs/architecture/01_GLOBAL_ARCHITECTURE.md`, `docs/audit/`

## Contexte
La GED n'est pas encore en usage réel ; aucun besoin d'extraction n'est confirmé par le terrain.

## Décision
Différer. Quand le besoin est confirmé : évaluer d'abord un **moteur local** (type Tesseract avec pré-traitement), puis seulement un service externe via l'**AI Gateway**, avec **validation humaine** des champs extraits.

## Conséquences
Évite un composant lourd sans usage. Les documents contiennent des données personnelles : le traitement local est préférable par défaut.

## Alternatives écartées
OCR immédiat (aucune donnée à valoriser) ; service externe d'emblée (données personnelles).

## Déclencheur de réévaluation
GED en production et besoin d'extraction confirmé par les entretiens.
