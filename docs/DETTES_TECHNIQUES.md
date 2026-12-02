# Dettes techniques et décisions en attente

Tout ce qui demande une **validation humaine** ou une **décision** est consigné ici plutôt que supposé ou bloquant. Rien de ce qui suit n'est présenté comme fait.
Statuts : `OUVERTE` (décision ou travail attendu). Mise à jour : 2026-12-02.

## Finance (FIN-1, FIN-2) — `docs/architecture/13_MOTEUR_FINANCIER.md`
| Id | Dette | Pourquoi ce n'est pas fait |
|---|---|---|
| D-FIN-1 | Plan comptable applicable et règles de clôture à valider par un professionnel (expert-comptable) | aucune conformité ne peut être affirmée sans validation |
| D-FIN-2 | Traitement des fonds des propriétaires (compte mandant) | décision métier et réglementaire |
| D-FIN-3 | Générer automatiquement les écritures depuis les règlements de loyer (`MouvementLoyer`) | dépend de D-FIN-1 et D-FIN-2 |
| D-FIN-4 | Politique de réouverture d'une période clôturée (aujourd'hui : irréversible) | décision de gouvernance comptable |
| D-FIN-5 | Justificatif obligatoire lié à la GED (aujourd'hui : référence texte facultative) | décision de procédure |
| D-FIN-6 | Écrans et API versionnée : grand livre, balance, relevé des règlements, rapprochement | services faits et testés, aucune interface branchée. Les pannes de base sont déjà traduites par les services eux-mêmes en une erreur métier lisible (`core/pannes.py`) : un écran n'a qu'à l'afficher |
| D-FIN-7 | Rapprochement bancaire, factures, devis, budgets, commissions, dépôts de garantie : non modélisés | besoin à cadrer avec un utilisateur réel avant de construire |
| D-FIN-9 | `ouvrir_periode` vérifie le chevauchement sans verrou : deux appels simultanés peuvent créer deux périodes qui se chevauchent | revue indépendante ; verrou d'agence à prévoir |
| D-FIN-8 | Un cumul antérieur au journal plus des règlements journalisés est classé « écart » (prudent) | un jeu de reprise d'ouverture serait nécessaire |

## Performance (PERF-1) — `docs/ops/PERFORMANCE.md`
| D-PERF-1 | Pagination, tri et filtres sur toutes les listes (aucune pagination aujourd'hui) | à faire avec l'interface (UI-2) |
| D-PERF-2 | Accueil encore à 40+ requêtes : à remesurer sur PostgreSQL avec un volume réaliste | mesure SQLite non représentative |
| D-PERF-3 | Index supplémentaires : seulement après `EXPLAIN` sur PostgreSQL | aucune supposition |

## SaaS et exploitation (SAAS-1, SAAS-2) — `docs/ops/EXPLOITATION_SAAS.md`
| D-SAAS-1 | Choix du prestataire de paiement, plans et prix, délai de grâce d'un impayé | décisions commerciales |
| D-SAAS-2 | Attribuer un plan aux agences existantes ; créer l'essai à l'inscription d'une nouvelle agence | dépend de D-SAAS-1 ; sans abonnement, accès complet conservé |
| D-SAAS-3 | Traces distribuées (OpenTelemetry) et collecte centralisée des journaux | outil de supervision à choisir |
| D-SAAS-4 | RPO / RTO, sauvegarde hors site chiffrée, rétention, exercice trimestriel de restauration | objectifs à fixer avec les clients |
| D-SAAS-5 | Procédures d'incident à valider par l'exploitant | propriété de l'exploitation |
| D-SAAS-6 | Export des données et suppression à la résiliation (conservation légale, RGPD) | décision juridique |
| D-SAAS-7 | Quotas branchés seulement sur les utilisateurs (invitations) ; les documents ont un compteur mais aucun blocage d'envoi | à brancher avec les plans réels |
| D-SAAS-8 | Le contrôle d'abonnement ajoute une requête par écran métier | mesurer sur PostgreSQL ; cache seulement si démontré |
| D-SAAS-10 | Quota non verrouillé (deux invitations simultanées à la limite) et ré-invitation d'une adresse déjà invitée refusée à la limite | revue indépendante ; verrou de l'agence et révocation avant contrôle |
| D-SAAS-11 | `/readyz/` recalcule le plan de migrations à chaque appel : mettre en cache quelques secondes | revue indépendante |
| D-SAAS-12 | Masquage des secrets des journaux limité aux champs de premier niveau | revue indépendante |
| D-SAAS-9 | Les métriques sont par processus | agrégation côté collecteur |

## Qualité et gouvernance
| D-QA-1 | Anciens scripts de sabotage (mutation) supprimés : aucune preuve rejouable ; les nouveaux modules ont leurs tests de panne et d'immuabilité | non reconstruits volontairement |
| D-QA-2 | Aucune panne PostgreSQL réelle testée (fautes injectées seulement) ; test de concurrence des règlements exécuté en CI PostgreSQL uniquement | environnement |
| D-GOV-1 | Secrets dans l'historique Git non révoqués (REQ-DEC-18) | action de l'administrateur du dépôt |
| D-GOV-2 | Protection de la branche `master` | décision de l'équipe |
| D-GOV-3 | Cadre IA (`docs/ops/CADRE_IA.md` §6) à signer avant toute passerelle IA ; 4 décisions « zéro saisie » ; moteur de décision (analyses à choisir) ; seuils de maintenance (MAINT-2) | décisions et signatures humaines |
| D-GOV-4 | Chantiers différés : UI-2 (formulaires, tableaux, modales, mode sombre), AUTO-2, LIFE-2, IAM-2 à IAM-8, PIG-3 à PIG-6, QA-2 à QA-6 | planifiés, non commencés |
| D-REV-1 | Revue indépendante réalisée : PASS WITH WARNINGS, constats 1, 2, 3, 4 et 7 corrigés, les autres consignés ci-dessus | voir `docs/ops/REVUE_INDEPENDANTE.md` |
