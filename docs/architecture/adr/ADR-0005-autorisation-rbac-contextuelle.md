# ADR-0005 — Autorisation : RBAC configurable et contrôles contextuels minimaux, deny-by-default

**Statut :** PROPOSÉ · **Date :** 2026-11-24 · **Liens :** `docs/architecture/01_GLOBAL_ARCHITECTURE.md`, `docs/audit/`

## Contexte
Aucun rôle aujourd'hui ; les permissions se résument à `login_required` (88 usages). La mission demande RBAC et ABAC ; les rôles proposés ne sont pas universels (REQ-DEC-08).

## Décision
**RBAC** : un rôle est un ensemble de permissions `module.action`, configurable par organisation ; les rôles de la mission servent de **gabarits**. **Contrôles contextuels (ABAC)** ajoutés seulement quand un besoin les justifie (périmètre d'agence ou de portefeuille, relation avec le bien, sensibilité, état de l'objet). Vérification **dans le service**, jamais seulement dans la vue ou le gabarit ; **aucune permission = refus**.

## Conséquences
Modèle simple à raisonner et à tester ; extensible sans moteur de politiques externe. Une vue ou un service sans permission déclarée échoue à un test.

## Alternatives écartées
Moteur de politiques externe (OPA, XACML : surdimensionné) ; ABAC complet d'emblée (complexité sans cas d'usage) ; rôles fixes en dur (rigide).

## Déclencheur de réévaluation
Des règles d'accès qui ne se laissent plus exprimer par rôle et périmètre.
