# ADR-0007 — Événements métier internes avec table de sortie ; pas de courtier

**Statut :** PROPOSÉ · **Date :** 2026-11-24 · **Liens :** `docs/architecture/01_GLOBAL_ARCHITECTURE.md`, `docs/audit/`

## Contexte
Les modules s'appellent directement (`annonces` importe quatre applications ; cycle `md_locative` ↔ `md_extranet`) : audit 02, AR-5 et AR-8.

## Décision
Publier des **événements immuables** dans une **table de sortie** écrite dans la **même transaction** que le changement d'état ; un distributeur interne les remet aux abonnés (au moins une fois, idempotents). Pas de courtier de messages.

## Conséquences
Découple les modules sans infrastructure ; cohérence « tout ou rien » ; passage futur à un courtier sans toucher aux émetteurs. Le distributeur doit être supervisé (retard, échecs).

## Alternatives écartées
Signaux Django seuls (pas de garantie de livraison) ; courtier dès maintenant (exploitation disproportionnée) ; appels directs entre modules (statu quo, couplage).

## Déclencheur de réévaluation
Livraison vers l'extérieur ou volume qui dépasse un distributeur interne.

## Mise à jour du 2026-12-01
Premier code : `core/evenements.py`, tables `EvenementMetier` et `LivraisonEvenement`, commande `distribuer_evenements`. Une livraison par abonné (réussie, en échec, abandonnée après 5 tentatives), échec noté par sa classe d'erreur seulement. Aucun planificateur n'est configuré ; aucun événement n'est encore publié par un écran.
