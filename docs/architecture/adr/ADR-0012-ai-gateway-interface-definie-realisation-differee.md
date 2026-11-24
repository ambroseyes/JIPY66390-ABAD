# ADR-0012 — AI Gateway : interface et règles définies, réalisation différée

**Statut :** PROPOSÉ · **Date :** 2026-11-24 · **Liens :** `docs/architecture/01_GLOBAL_ARCHITECTURE.md`, `docs/audit/`

## Contexte
Aucune donnée à exploiter ; invariant stratégique « moteur de données différé » ; fondation (isolation, rôles, audit) absente.

## Décision
Fixer dès maintenant l'**interface** et les **garde-fous** (`06_AI_GATEWAY.md`) : porte unique, cas d'usage déclarés, minimisation, recommandation sans commande, validation humaine pour les actions sensibles, traçabilité, repli sans IA. **Ne rien construire** avant les conditions préalables.

## Conséquences
L'IA n'entrera pas par des appels dispersés. Aucun coût ni risque tant que rien n'est construit.

## Alternatives écartées
Appels directs à un fournisseur depuis les modules (perte de contrôle, de traçabilité et de maîtrise des données) ; IA autonome (contraire à la règle « l'IA ne remplace pas la validation humaine »).

## Déclencheur de réévaluation
MOD-00 en production chez un pilote et cas d'usage validés par le terrain.
