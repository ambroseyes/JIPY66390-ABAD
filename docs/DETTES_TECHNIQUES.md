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
| D-FIN-6 | ~~résolue~~ Écrans en lecture seule : balance et détail d'un compte, relevé et rapprochement des règlements ; pannes de base traduites en message lisible, testées avec une vraie `OperationalError`. Reste l'API versionnée (non demandée) | fait |
| D-FIN-7 | Rapprochement bancaire, factures, devis, budgets, commissions, dépôts de garantie : non modélisés | besoin à cadrer avec un utilisateur réel avant de construire |
| D-FIN-9 | ~~résolue~~ `ouvrir_periode` prend le verrou de l'agence (`core.scope.verrouiller_agence`) | fait |
| D-FIN-8 | Un cumul antérieur au journal plus des règlements journalisés est classé « écart » (prudent) | un jeu de reprise d'ouverture serait nécessaire |

## Performance (PERF-1) — `docs/ops/PERFORMANCE.md`
| D-PERF-1 | Pagination (50 lignes, `core.pagination.paginer`) faite sur les listes de locataires, baux, relances et documents ; page erronée jamais en erreur. Restent : les autres listes (comptabilité, travaux, mandats), le tri et les filtres, qui relèvent de l'interface (UI-2) | partiel |
| D-PERF-2 | Mesuré sur PostgreSQL 16 le 2026-12-02 avec le jeu de démonstration (77 échéances, 5 baux, 5 locataires) : accueil **53 requêtes, p50 62 ms, p95 71 ms** ; baux, locataires, relances, grand livre, graphe : 8 à 9 requêtes, p95 sous 12 ms. Le budget proposé (30 requêtes, 200 ms) est tenu en durée, dépassé en nombre de requêtes sur l'accueil. Volume trop petit pour conclure : à refaire avec plusieurs milliers de fiches avant de regrouper les `COUNT` en agrégats | partiel |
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
| D-SAAS-10 | ~~résolue~~ Quota contrôlé sous le verrou de l'agence, après révocation de l'ancienne invitation (annulée si refus) | fait |
| D-SAAS-11 | ~~résolue~~ `/readyz/` garde « tout est appliqué » 10 s ; un « pas prêt » n'est jamais mis en cache | fait |
| D-SAAS-12 | ~~résolue~~ Masquage récursif des secrets dans les dictionnaires et listes des journaux | fait |
| D-SAAS-9 | Les métriques sont par processus | agrégation côté collecteur |

## Qualité et gouvernance
| D-QA-1 | Anciens scripts de sabotage supprimés. Preuve rejouable de remplacement pour les verrous : désactiver `select_for_update` dans `core.scope.verrouiller_agence` fait échouer `test_concurrence_agence` sur PostgreSQL ; pas de rejeu automatisé des autres modules | partiel |
| D-QA-2 | Concurrence des verrous d'agence prouvée sur PostgreSQL (`tests/test_concurrence_agence.py`, sans verrou : échec 3 fois sur 3). **Coupure PostgreSQL réelle testée le 2026-12-02** (conteneur arrêté pendant qu'une session était ouverte, mode production) : aucune fuite (ni trace, ni hôte, ni port) sur 6 écrans et sondes. Constat : les sessions étant en base, la couche de session échoue avant la vue : tout répond par la page 500 générique, **y compris `/healthz/` et `/readyz/` (500 au lieu de 503) : corrigé pour les sondes (`core/sondes.py`, servies avant la session, vérifié sur la coupure réelle : 503)**, et les messages « momentanément indisponible » des écrans ne s'affichent que pour une panne partielle. **Décision du 2026-12-02 : cache serveur (Redis, `DJANGO_REDIS_URL`) : fait.** Coupure PostgreSQL réelle rejouée avec Redis : les trois écrans financiers répondent 503 avec le message lisible (plus de 500) ; `/healthz/` et `/readyz/` 503. Corrigé au passage : le chargement de l'utilisateur (paresseux, en base) échouait hors du `try` de `AbonnementMiddleware`. `/readyz/` sonde Redis. Kit local : service `cache`. Reste : la production réelle (Redis géré, TLS) dépend de l'hébergeur retenu | ~~résolue~~ pour le code, hébergement à décider |
| D-QA-3 | `tests/test_panne_toutes_routes.py` injecte une `OperationalError` sur les tables métier pour toutes les routes (GET et POST, paramètres factices) et vérifie l'absence de fuite ; mutation vérifiée. Limite : les POST sont envoyés sans données valides, donc un formulaire peut être refusé avant d'atteindre l'écriture ; les routes déclarées par `re_path` sont ignorées | partiel |
| D-GOV-1 | Secrets dans l'historique Git non révoqués (REQ-DEC-18) | action de l'administrateur du dépôt |
| D-GOV-2 | Protection de la branche `master` | décision de l'équipe |
| D-GOV-3 | Cadre IA (`docs/ops/CADRE_IA.md` §6) à signer avant toute passerelle IA ; 4 décisions « zéro saisie » ; moteur de décision (analyses à choisir) ; seuils de maintenance (MAINT-2) | décisions et signatures humaines |
| D-GOV-4 | Chantiers différés : UI-2 (formulaires, tableaux, modales, mode sombre), AUTO-2, LIFE-2, IAM-2 à IAM-8, PIG-3 à PIG-6, QA-2 à QA-6 | planifiés, non commencés |
| D-GOV-5 | **La CI GitHub n'a jamais démarré** : les 60 derniers runs (depuis au moins le 2026-11-26, sur `master` comme sur les branches) sont en `startup_failure` à 0 s, sans motif lisible par l'API ; le fichier `.github/workflows/ci.yml` est valide et les Actions sont activées. Toute la validation de ce chantier est donc LOCALE (`bash scripts/ci.sh`) ; le job PostgreSQL (et le test de concurrence) n'a jamais tourné à distance | action de l'administrateur du dépôt : onglet Actions, facturation/limite de dépense ou restriction du compte ; relancer un run ensuite |
| D-REV-1 | Revue indépendante réalisée : PASS WITH WARNINGS, constats 1, 2, 3, 4 et 7 corrigés, les autres consignés ci-dessus | voir `docs/ops/REVUE_INDEPENDANTE.md` |
