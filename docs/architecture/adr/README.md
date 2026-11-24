# Registre des décisions d'architecture (ADR)

Date : 24 novembre 2026 · Toutes les décisions sont **PROPOSÉES**, aucune n'est approuvée ni réalisée. Une décision n'est enregistrée comme tranchée que sur la parole explicite du responsable humain.

Format : Contexte (avec preuve) · Décision · Conséquences · Alternatives écartées · Déclencheur de réévaluation.

| ADR | Décision | Statut |
|---|---|---|
| [ADR-0001](ADR-0001-monolithe-modulaire-django.md) | Monolithe modulaire Django, sans microservices | PROPOSÉ |
| [ADR-0002](ADR-0002-rendu-serveur-api-au-premier-consommateur.md) | Rendu serveur d'abord ; API REST seulement au premier consommateur | PROPOSÉ |
| [ADR-0003](ADR-0003-postgresql-ue-production.md) | PostgreSQL (UE) pour la production, après correction des types | PROPOSÉ |
| [ADR-0004](ADR-0004-organisation-frontiere-de-tenant.md) | L'organisation est la frontière de tenant ; le périmètre est appliqué par l'accès aux données | PROPOSÉ |
| [ADR-0005](ADR-0005-autorisation-rbac-contextuelle.md) | Autorisation : RBAC configurable et contrôles contextuels minimaux, deny-by-default | PROPOSÉ |
| [ADR-0006](ADR-0006-audit-ajout-seul.md) | Piste d'audit en ajout seul dans la base de données | PROPOSÉ |
| [ADR-0007](ADR-0007-evenements-internes-table-de-sortie.md) | Événements métier internes avec table de sortie ; pas de courtier | PROPOSÉ |
| [ADR-0008](ADR-0008-pas-de-redis-celery-sans-besoin.md) | Pas de Redis ni de Celery avant un besoin mesuré | PROPOSÉ |
| [ADR-0009](ADR-0009-stockage-prive-objet-s3.md) | Fichiers : stockage privé ; objet compatible S3 à l'hébergement | PROPOSÉ |
| [ADR-0010](ADR-0010-recherche-postgresql-d-abord.md) | Recherche : PostgreSQL d'abord, pas de moteur dédié | PROPOSÉ |
| [ADR-0011](ADR-0011-ocr-document-intelligence-differes.md) | OCR et Document Intelligence différés | PROPOSÉ |
| [ADR-0012](ADR-0012-ai-gateway-interface-definie-realisation-differee.md) | AI Gateway : interface et règles définies, réalisation différée | PROPOSÉ |
| [ADR-0013](ADR-0013-graphe-immobilier-relationnel.md) | Property Intelligence Graph en relationnel, pas de base de graphe | PROPOSÉ |
| [ADR-0014](ADR-0014-workflows-machines-a-etats.md) | Workflows : machines à états explicites et composables | PROPOSÉ |
| [ADR-0015](ADR-0015-interface-rendu-serveur-unifie.md) | Interface : rendu serveur unifié sous un seul shell ; pas d'application monopage ; PWA différée | PROPOSÉ |
