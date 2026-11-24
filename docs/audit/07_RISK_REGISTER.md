# 07 — Registre des risques

Date : 24 novembre 2026 · Mission 1 : aucun code modifié. Consolide `01` à `06` ; chaque risque renvoie aux constats d'origine.
Probabilité (P) : **Élevée** (déjà observé), **Moyenne** (plausible sans condition rare), **Faible**. Impact (I) : Élevé, Moyen, Faible. Gravité : CRITICAL · HIGH · MEDIUM · LOW · INFO.
**Aucun risque n'est classé CRITICAL** : aucune vulnérabilité exploitable sans compte n'est confirmée, et aucune vulnérabilité connue n'existe dans les dépendances.

| ID | Risque | Constats liés | P | I | Gravité | Mitigation | Effort | Propriétaire | Statut |
|---|---|---|---|---|---|---|---|---|---|
| R-01 | Un compte accède aux données d'un autre (par identifiant ou par clé étrangère forgée) | SEC-01, SEC-02, DB-09 | Élevée | Élevé | HIGH | test d'isolation générique d'abord ; filtre de compte ; formulaires restreints | 16 h | développement | à engager (Phase 1) |
| R-02 | Suppression de données par un lien ou une image (GET) | SEC-03, UX-07 | Élevée | Élevé | HIGH | confirmation puis POST pour 11 vues ; test générique | 8 h | développement | à engager |
| R-03 | **Secrets de l'historique non révoqués**, puis partage du code | SEC-04 | Élevée | Élevé | HIGH | rotation (REQ-DEC-18) **avant** tout partage ; aucune poussée d'ici là | action humaine | **responsable humain** | **BLOQUÉ** |
| R-04 | **Droits sur le code non établis** (le dépôt Vue a plusieurs auteurs tiers ; ce dépôt-ci n'a pas été audité sur ce point) | — (STRAT-DEC-07) | Moyenne | Élevé | HIGH | clarification écrite avant toute commercialisation ou levée de fonds | action humaine | **responsable humain** | OUVERT |
| R-05 | **Passage à PostgreSQL bloqué** par SIRET et téléphones en entiers ; échecs de migration | DB-01, DB-02, DB-19 | Élevée | Moyen | HIGH | conversions en trois temps, jouées sur une copie, avant Phase 4 | 6 à 10 h | développement | à engager |
| R-06 | **Perte de données comptables** par `CASCADE` ou suppression en cascade | DB-05, DB-06 | Moyenne | Élevé | HIGH | `PROTECT`, suppression logique, sauvegarde testée | 6 h + Phase 4 | développement | à engager |
| R-07 | Corruption des données financières (texte, pas d'équilibre) | DB-03, DB-04, FN-4 | Moyenne | Élevé | HIGH | types décimaux, contraintes ; noyau d'écritures après analyse métier | 8 h puis 40 à 60 h | développement + métier | à engager |
| R-08 | **Deuxième prêt impossible** (échéance n° 1 unique globalement) et blocages d'unicité entre agences | DB-08, SEC-05, FN-3 | Élevée | Moyen | HIGH | unicités par compte | 6 à 8 h | développement | à engager |
| R-09 | **Aucune restauration possible** : pas de sauvegarde, SQLite, pas de journalisation ni de supervision | SEC-10, AR-9, QL-05 | Élevée | Élevé | HIGH | Phase 4 : PostgreSQL, sauvegarde **restaurée avec succès**, journalisation | 23 à 25 h | développement + hébergement | BLOQUÉ par la décision D4 |
| R-10 | Absence d'agence, d'équipe et de rôles : produit inutilisable par une agence de plusieurs personnes | AR-1 | Élevée | Moyen | HIGH (produit) | Organisation, membres, rôles | 30 à 40 h | développement | DÉCISIONS D2, D3 |
| R-11 | **Aucune piste d'audit** : actions sensibles et écritures sans trace | DB-13, SEC-10 | Élevée | Moyen | HIGH | table d'audit en ajout seul | 12 à 16 h | développement | à engager (Phase 3) |
| R-12 | **Régression non détectée** : couverture inégale, pas de CI | QL-02, QL-03 | Élevée | Moyen | MEDIUM | tests génériques, mesure de couverture, CI | 12 h | développement | à engager |
| R-13 | Clé privée de paiement lisible en base et à l'écran | SEC-06 | Moyenne | Moyen | MEDIUM | décision D8 : nature de la valeur ; chiffrement ou coffre | 4 h | développement | OUVERT |
| R-14 | Extranet inscrit un mot de passe par e-mail si « réparé » sans refonte | SEC-07, FN-1 | Faible | Moyen | MEDIUM | désactiver ou jeton d'activation (D5) | 2 à 12 h | développement | OUVERT |
| R-15 | Force brute sur la connexion | SEC-08 | Moyenne | Moyen | MEDIUM | limitation des tentatives | 3 h | développement | à engager |
| R-16 | Interface à deux chartes : utilisateur perdu entre modules | UX-01 à UX-06 | Élevée | Moyen | MEDIUM | migration module par module | ≈ 64 h | développement | conditionnel |
| R-17 | **Ambition supérieure à la capacité** (6 h par semaine ; Fondations ≈ 4 à 5 mois) | — | Élevée | Moyen | MEDIUM | phases conditionnelles, un incrément à la fois | — | responsable humain | structurel |
| R-18 | **Avancer sans retour terrain** : construire MOD-00, locatif ou IA avant les entretiens | — | Moyenne | Élevé | MEDIUM | porte des 8 à 10 entretiens avant les phases 5 à 7 | — | responsable humain | structurel |
| R-19 | Migration de la propriété (`user` → organisation) sur des données de production **inconnues** | AR-1, DB-09 | Moyenne | Élevé | HIGH | décision D3 d'abord ; copie, réversibilité | — | responsable humain | OUVERT |
| R-20 | Dépendance à des composants vieillissants (`django-templated-mail`) | SEC-18 | Faible | Faible | LOW | évaluer le remplacement ; `pip-audit` en CI | 1 h | développement | à surveiller |

## Lecture

Les risques HIGH se regroupent en **trois familles** : (1) **isolation et suppression** (R-01, R-02) : corrigeables en quelques dizaines d'heures sans décision ; (2) **données** (R-05 à R-09) : demandent la décision D3 sur l'existence de données de production, puis des migrations prudentes ; (3) **actions humaines** (R-03, R-04) : rotation des secrets et droits sur le code, qui conditionnent tout partage.
Les risques R-17 et R-18 sont des risques de **conduite** : ils se traitent par le séquencement du plan (`docs/ROADMAP.md`), pas par du code.
