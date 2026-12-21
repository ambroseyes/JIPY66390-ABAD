# Abonnements — état constaté

- Modèles `abonnements` : `Plan`, `QuotaPlan`, `FonctionnalitePlan`, `Abonnement` (**OneToOne vers `Organisation`**, jamais vers `User`), `EvenementAbonnement` (immuable, auteur `PROTECT`), `PaiementRecu` (idempotent par fournisseur+référence).
- Séparé de l'identité et des rôles : aucune permission n'est déduite du plan (`peut` ne lit jamais l'abonnement). Le plan ne gouverne que : niveau d'accès (complet/lecture/bloqué), fonctionnalités, quotas.
- Transitions : essai→actif/suspendu/résilié, actif→impayé/suspendu/résilié, impayé→actif/suspendu/résilié, suspendu→actif/résilié, résilié terminal ; réservées au superutilisateur, avec motif obligatoire et événement immuable.
- Quota « utilisateurs » = adhésions + invitations en attente, vérifié sous verrou d'agence à l'invitation.
- Sans abonnement : essai implicite de 45 jours (`ABONNEMENTS_ESSAI_DEPUIS`).
- Les données et identités ne sont jamais modifiées par un changement de statut (prouvé : `test_identite_transversal`, `test_identite_migration_compat`).

## Corrigé
Application de l'abonnement de l'agence **active** (voir `ACCESS_CONTROL_ARCHITECTURE.md`).

## Non couvert / à noter
- Montée/descente de plan : aucune fonction de changement de plan dans l'existant (seulement souscription et statut). Fournie par la branche « offres/quotas » (**non fusionnée**, non vérifiée ici).
- Le quota n'est pas revérifié à l'acceptation d'une invitation (il l'est à l'envoi, invitations en attente comptées) : acceptable, car l'invitation réserve la place.
- Abonnement personnel (usage individuel) : inexistant ; le souscripteur est toujours une agence.
