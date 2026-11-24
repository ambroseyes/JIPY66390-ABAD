# ADR-0015 — Interface : rendu serveur unifié sous un seul shell ; pas d'application monopage ; PWA différée

**Statut :** PROPOSÉ · **Date :** 2026-11-24 · **Liens :** `docs/architecture/01_GLOBAL_ARCHITECTURE.md`, `docs/audit/`

## Contexte
Deux familles de gabarits et de chartes coexistent (audit 05, UX-01) ; le shell `base_app.html` est testé (contrastes, focus, clavier). Les agences visées sont peu techniques.

## Décision
Unifier l'interface sous **`base_app.html` et `serenity.css`**, module par module, avec des partiels communs (fil d'Ariane, confirmation, état vide, champ de formulaire) ; **améliorations progressives** seulement quand elles servent. **Pas de réécriture en application monopage.** Une PWA n'est envisagée qu'**après** l'API v1 et un besoin terrain confirmé.

## Conséquences
Une seule interface à maintenir et à tester ; l'accessibilité acquise est conservée.

## Alternatives écartées
Application monopage (réécriture sans bénéfice démontré) ; conserver deux interfaces (statu quo).

## Déclencheur de réévaluation
Usage interactif lourd démontré ; besoin hors ligne ou mobile confirmé par le terrain.
