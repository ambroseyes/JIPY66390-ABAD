# ROADMAP — feuille de route de JIPY66390-ABAD

Date : 24 novembre 2026. **PROPOSÉ** : aucun incrément n'est commencé. Chaque incrément suit la méthode du projet : **tests d'abord (rouge, puis vert), preuve exécutée, commit local, rien de poussé sans accord**.
Heures : estimations DÉDUITES ; la capacité du projet est de **6 h par semaine** (REQ-DEC-23), soit environ un incrément par semaine. Les phases 1 à 4 sont exactement le périmètre de la phase **Fondations**, la seule autorisée après G0.

## Phase 0 — Prérequis humains (hors capacité de développement)

| # | Action | Responsable | Débloque |
|---|---|---|---|
| P0.1 | Rotation des secrets de l'historique (REQ-DEC-18) | vous | tout partage de code, toute poussée |
| P0.2 | Clarification des droits sur le code (STRAT-DEC-07) | vous | tout partage de code, client ou pilote |
| P0.3 | Décisions D2, D3, D4 du `DECISION_LOG.md` | vous | Phases 2, 3 et 4 |
| P0.4 | 8 à 10 entretiens terrain (REQ-DEC-22) | vous | Phases 5 et 6 |

## Phase 1 — Sécurité et isolation complètes (porte G3) — **peut démarrer sans décision**

| # | Incrément | Corrige | Critère d'acceptation | Heures |
|---|---|---|---|---|
| R1.0 | Tests génériques **écrits d'abord** : isolation par identifiant sur toutes les URL à paramètre, et « aucun GET ne supprime » | filet pour tout le reste | tests rouges sur S1 et S3, puis verts au fil des correctifs | 5 |
| R1.1 | Filtrer les accès par identifiant de l'extranet par compte, avec réponse 404 | S1 | test : un compte B ne peut ni inscrire ni désinscrire un propriétaire du compte A | 3 |
| R1.2 | Restreindre les clés étrangères des formulaires de `md_cptable`, `md_finance`, `md_travaux`, `md_extranet` (modèle : `md_reg` et `md_GED`) | S2 | test : un identifiant forgé d'un autre compte est refusé à la création et à la modification | 8 |
| R1.3 | Les 11 suppressions passent en confirmation puis POST (modèle : `md_reg`) | S3 | test générique R1.0 vert ; aucune suppression par GET | 8 |
| R1.4 | Retirer `\|safe` de `success.html` ; HSTS, en-tête de proxy TLS, `CSRF_TRUSTED_ORIGINS` ; `LOGGING` | S6, S7 | `check --deploy` sans avertissement hors clé ; message HTML injecté s'affiche échappé | 5 |
| R1.5 | Limitation des tentatives de connexion | S9 | test : blocage après N échecs | 3 |
| R1.6 | Petits défauts : `print`, `KeyError` dans `clean_date_fin`, `__str__`, `return` manquant ; **README qui annonce le dépôt « remplacé »** (contredit REQ-DEC-09) | D12, QL-04 | tests ciblés verts ; README conforme à la décision | 2,5 |
| R1.7 | **Extranet** : corriger (jeton d'activation, aucun mot de passe par e-mail) **ou** désactiver l'inscription | S5 | selon décision **D5** | 2 à 12 |
| R1.8 | Unicités par compte pour `md_cptable`, `md_finance`, `md_travaux`, `md_extranet`, `md_GED` | S4 | test : deux comptes peuvent utiliser le même code ; migration jouée depuis une base vide et depuis une copie de données | 6 à 8 (décision **D3**) |
| | **Sous-total Phase 1** | | | **42 à 54 h ≈ 7 à 9 semaines** |

## Phase 2 — Agence, équipe, rôles (Fondations ; décisions D2 et D3)

| # | Incrément | Heures |
|---|---|---|
| R2.1 | Application `core` : `Organisation`, `Membre(rôle)`, périmètre ; migration de reprise automatique (un compte, une organisation) | 12 à 16 |
| R2.2 | Appliquer le périmètre aux modules, en commençant par `md_reg` et `md_GED` | 10 à 14 |
| R2.3 | Rôles (gérant, collaborateur, lecture seule) appliqués dans les vues | 8 à 10 |
| | **Sous-total Phase 2** | **30 à 40 h ≈ 5 à 7 semaines** |

## Phase 3 — Piste d'audit (Fondations)

| # | Incrément | Heures |
|---|---|---|
| R3.1 | `AuditEvent` en ajout seul et service d'écriture ; journalisation des actions sensibles | 10 à 14 |
| | **Sous-total Phase 3** | **≈ 2 à 3 semaines** |

## Phase 4 — Hébergement, sauvegarde, intégration continue (Fondations ; décision D4)

| # | Incrément | Heures |
|---|---|---|
| R4.1 | Intégration continue minimale : tests, `check`, migrations depuis une base vide | 3 |
| R4.2 | Conteneur d'exécution | 4 |
| R4.3 | PostgreSQL (UE) et migration depuis SQLite ; configuration de la base et de l'e-mail par l'environnement | 10 |
| R4.4 | Sauvegarde et **restauration testée** | 6 à 8 |
| | **Sous-total Phase 4** | **23 à 25 h ≈ 4 semaines** |

**Total phases 1 à 4 : environ 105 à 133 h, soit 18 à 22 semaines (4 à 5 mois) à 6 h par semaine.** Le coût d'hébergement est à chiffrer avec la décision D4 (plafond de 300 € par mois).

## Phases conditionnelles — **ne démarrent qu'après les entretiens et une décision GO**

| Phase | Contenu | Heures estimées | Condition |
|---|---|---|---|
| 5 | **MOD-00 minimal** : échéances, pièces, preuves ; matrice réglementaire validée par un juriste ; moteur fail-closed ; dossier de preuve | 40 à 60 | G3 franchie ; entretiens ; REQ-DEC-05 et 20 résolus |
| 6 | Gestion locative (écrans de locataires, baux, loyers, quittances) et migration de `md_travaux` | 60 à 100 | wedge confirmé par le terrain (REQ-DEC-02) |
| 7 | Automatisation (échéances, relances planifiées) puis assistance IA explicable | à définir | MOD-00 en production chez un pilote ; données propres ; validation humaine systématique |

## Dépendances

R1.0 précède R1.1 à R1.3 · R1.8 attend D3 · Phase 2 attend D2 et D3, et R1.2 · Phase 3 attend la Phase 2 (acteur et organisation) · Phase 4 attend D4 · Phases 5 à 7 attendent les entretiens.
