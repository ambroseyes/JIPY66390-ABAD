# 10 — Cycle de vie immobilier unifié : état réel, conception composable, plan de migration

Date : 1er décembre 2026. Complète `ADR-0007` (événements), `ADR-0014` (machines à états), `05_EVENTS_ARCHITECTURE.md` et `09_PROPERTY_GRAPH.md`.
Preuves : **[V]** relevé par introspection ou exécution le 2026-12-01 · **[R]** relevé par lecture du code · **PROPOSÉ** : conception, rien n'est construit ni décidé avec le métier.

## 1. Les 28 étapes face au code réel

Aucune étape n'est supposée obligatoire pour tous les biens (§ 3.4). « Existe » veut dire : un écran **et** un modèle.

| # | Étape | État dans le code | Preuve |
|---|---|---|---|
| 1 | Acquisition d'un bien | **Absent** | `md_transaction` est vide [V] |
| 2 | Entrée dans un portefeuille | **Absent** (aucun modèle « portefeuille ») | recherche dans tous les `models.py` [V] |
| 3 | Enregistrement et qualification | **Minimal** : un bien n'a qu'une désignation | `FICHE_BIEN_LOCATIVE_locat` : 1 champ [V] |
| 4 | Gestion du propriétaire | **Existe**, basique (nom, adresse, e-mail) | `md_reg` : écrans propriétaires [V] |
| 5 | Mandat | **Existe**, deux états implicites : projet puis mandat (`is_mandat`), transformation par POST | `md_reg` [V] |
| 6 | Mise en location | **Minimal** : une « location » n'a qu'un nom | `FICHE_LOCATION_locat` [V] |
| 7 | Commercialisation | **Absent** (`annonces` est un tableau de bord d'échéances) | [V] |
| 8–10 | Visites, candidatures, sélection | **Absents** | aucun modèle [V] |
| 11 | Contrat (bail) | **Existe**, **sans statut** : seulement des dates et des montants | `FICHE_CONTRAT_BAIL_locat` [V] |
| 12 | État des lieux | **Modèle seul** : type entrée ou sortie, aucune route | `md_etat_lieu` absent de `src/urls.py` [V] |
| 13 | Occupation | **Partiel** : locataire et dates du bail ; pas d'entité « occupation » | [V] |
| 14 | Facturation | **Existe** : échéances de loyer et quittances | `EcheanceLoyer`, `md_locative/quittances.py` [V] |
| 15 | Encaissement | **Existe** : montant réglé, date du dernier règlement | `EcheanceLoyer` [V] |
| 16 | Gestion des charges | **Partiel** : montant mensuel de charges ; aucune régularisation | [V] |
| 17 | Incidents | **Existe** : sinistres (ouvert, fermé) | `md_travaux` [V] |
| 18 | Travaux | **Existe** : dossiers (prévision, en attente, en cours, terminée), interventions, ordres de service | `md_travaux` [V] ; couverture de tests inégale (`QA_STRATEGY.md`) |
| 19 | Prestataires | **Minimal** : un fournisseur n'a qu'un nom, lié au dossier par `FICHE_AUTRE_INFOS` | [V] |
| 20 | Assurance | **Absent** (seule l'assurance emprunteur d'un prêt existe) | [V] |
| 21 | Renouvellement | **Absent** pour le bail | [V] |
| 22–26 | Fin de contrat, départ, état des lieux de sortie, remise en état, relocation | **Absents** (le modèle d'état des lieux connaît « sortie », sans écran) | [V] |
| 27 | Vente | **Absent** | `md_transaction` vide [V] |
| 28 | Archivage | **Absent** (suppression logique non commencée : D5) | `DATA_QUALITY.md` |

**Hors des 28 mais déjà présents** : relances de loyer (brouillon → validée → envoyée, avec validation humaine obligatoire), échéances de conformité (à faire ↔ fait, suite automatique), prêts, comptabilité, documents.

**Constat sur les transitions existantes [R]** : `marquer_echeance_faite`, `rouvrir_echeance_conformite`, `valider_relance`, `envoyer_relance_email` répètent chacune à la main le même schéma (verrou, contrôle de l'état, changement, piste d'audit, message). La règle métier vit dans la vue : elle n'est ni réutilisable, ni testable seule, et ne peut déclencher aucune autre action.

## 2. Ce que LIFE-1 apporte (construit et testé)

| Brique | Rôle | Fichier |
|---|---|---|
| Machine à états | données immuables : états, transitions, permission, garde, effet, événement ; validée à la construction (état inconnu, transition en double, état inaccessible) | `core/machine.py` |
| Application d'une transition | `appliquer` décide sans base ; `effectuer_transition` relit l'état **sous verrou**, l'enregistre et publie l'événement **dans la même transaction** | `core/machine.py` |
| Événements immuables | table de sortie : faits passés versionnés (`echeance_conformite.faite.v1`), avec organisation, objet, acteur, corrélation | `core/evenements.py`, `core.EvenementMetier` |
| Abonnés composables | un événement → N abonnés, chacun avec **sa propre livraison** ; un abonné en échec ne bloque ni les autres ni l'événement ; ses écritures sont annulées ; échec noté par sa classe d'erreur seulement ; abandon après 5 tentatives, signalé | `core/evenements.py`, `core.LivraisonEvenement` |
| Distribution | commande à planifier ; sort en erreur s'il existe une livraison abandonnée | `manage.py distribuer_evenements` |
| Machine de référence | échéance de conformité (à faire ↔ fait), mêmes règles que les vues actuelles | `md_conformite/cycle.py` |

**Ce que LIFE-1 ne fait pas** : aucune vue n'est branchée sur la machine ; **aucun événement n'est donc publié en production** ; aucun planificateur n'est configuré pour `distribuer_evenements` ; aucune API ; aucune des 27 autres étapes.

## 3. Conception (PROPOSÉ)

### 3.1 Composer des petits cycles, pas un grand workflow

Chaque objet métier a **sa** machine ; les machines ne s'appellent pas : elles s'écoutent par événements. Ajouter, retirer ou modifier un cycle ne touche pas les autres.

```mermaid
flowchart LR
    subgraph Machines
        M[Mandat] --- B[Bail] --- L[Échéance de loyer] --- R[Relance]
        T[Dossier de travaux] --- S[Sinistre]
        C[Échéance de conformité]
    end
    M -- mandat.signe.v1 --> E((Événements))
    B -- bail.signe.v1 / bail.termine.v1 --> E
    L -- loyer.en_retard.v1 --> E
    S -- incident.declare.v1 --> E
    E --> A1[abonné : proposer une relance]
    E --> A2[abonné : créer les échéances de conformité]
    E --> A3[abonné : proposer un état des lieux]
    E --> A4[abonné : notifier le gérant]
```

Un événement déclenche plusieurs actions **sans dupliquer la logique** : la règle « qu'est-ce qu'un loyer en retard » reste dans la machine du loyer ; les abonnés ne la réécrivent pas, ils réagissent au fait.

### 3.2 Machines proposées (états ; les transitions existantes sont marquées)

```mermaid
stateDiagram-v2
    direction LR
    state "Mandat" as Mandat {
        [*] --> projet
        projet --> mandat: transformer (existe, par POST)
        mandat --> expire: échéance atteinte
        mandat --> retire: retrait motivé
    }
    state "Bail" as Bail {
        [*] --> brouillon
        brouillon --> signe: signer
        signe --> en_cours: date de début atteinte
        en_cours --> preavis: congé reçu
        en_cours --> renouvele: renouveler
        preavis --> termine: date de fin atteinte
        termine --> [*]
    }
    state "Relance de loyer" as Relance {
        [*] --> brouillon_r
        brouillon_r --> validee: valider (existe, personne obligatoire)
        validee --> envoyee: envoyer (existe)
    }
    state "Échéance de conformité" as Conf {
        [*] --> a_faire
        a_faire --> fait: marquer_faite (machine LIFE-1)
        fait --> a_faire: rouvrir (machine LIFE-1)
    }
```

Dossier de travaux : prévision → en attente → en cours → terminée (statuts existants, transitions à définir avec le métier). Sinistre : ouvert → fermé (existant).
Le **bail n'a aujourd'hui aucun statut** : ses états seraient d'abord **dérivés** des dates, puis stockés (§ 5).

### 3.3 Validations, exceptions, permissions

| Sujet | Règle proposée |
|---|---|
| Permissions | une permission par transition protégée, vérifiée côté serveur par `peut(user, permission, organisation)` (IAM-1) ; refus par défaut ; une transition sans permission n'existe pas pour les actions sensibles |
| Gardes (validations) | règle métier pure qui renvoie un motif de refus, sans donnée personnelle (ex. date de réalisation obligatoire, déjà en place dans `MACHINE_ECHEANCE`) |
| Exceptions | quatre refus distincts : transition inconnue, état de départ invalide, permission refusée, garde refusée ; chacun est un fait traçable, aucun n'est avalé |
| Concurrence | état relu sous verrou ; deux clics ne passent pas deux fois la même transition |
| Événements | un par transition réussie, dans la même transaction : pas de changement sans événement, pas d'événement sans changement |

### 3.4 Étapes facultatives

Aucune étape n'est obligatoire. Principe : **la machine reste la même pour tous ; l'organisation choisit quelles activités sont actives** (gestion locative seule, transaction seule, syndic…). Les abonnés d'une activité inactive ne s'exécutent pas ; les transitions de l'activité n'apparaissent pas. Il faut décider où ce réglage vit (par agence, par portefeuille) : voir § 6.

### 3.5 Opérations automatiques (niveaux d'autonomie, `05_EVENTS_ARCHITECTURE.md` § 5)

| Opération | Niveau |
|---|---|
| notifier le gérant d'un loyer en retard ; classer un document | **automatique** (réversible, sans enjeu financier ni juridique) |
| proposer une relance, un état des lieux, une demande de devis | **assisté** : l'abonné prépare un brouillon, une personne agit |
| envoyer une relance, signer, clore un bail, émettre une quittance, toute écriture comptable | **jamais seul** : validation humaine obligatoire (déjà vrai pour les relances) |

## 4. Événements proposés

`mandat.signe.v1` · `mandat.expire.v1` · `bail.signe.v1` · `bail.demarre.v1` · `bail.conge_recu.v1` · `bail.termine.v1` · `loyer.en_retard.v1` · `loyer.regle.v1` · `incident.declare.v1` · `incident.clos.v1` · `travaux.demarres.v1` · `travaux.termines.v1` · `etat_des_lieux.signe.v1` · `echeance_conformite.faite.v1` et `echeance_conformite.rouverte.v1` (**déjà définis** dans `md_conformite/cycle.py`).
Les événements **temporels** (`bail.demarre`, `loyer.en_retard`, `mandat.expire`) ne sont produits par aucun écran : il faut une commande planifiée qui lit les dates. Aucun planificateur n'existe encore.

## 5. Plan de migration (sans rien casser)

Principe : **ajouter, brancher, comparer, retirer** ; jamais de réécriture d'un coup. Les vues actuelles et leurs tests restent le filet de sécurité.

| # | Incrément | Filet | Statut |
|---|---|---|---|
| LIFE-1 | moteur de machines, événements, abonnés, distribution, machine de référence (non branchée) | 56 tests, 24 sabotages du code, tous attrapés | **TESTED** |
| LIFE-2 | **brancher** `MACHINE_ECHEANCE` dans `marquer_echeance_faite` et `rouvrir_echeance_conformite` ; les tests existants des vues doivent rester verts sans modification ; premier abonné : piste d'audit | tests de conformité existants | NOT_STARTED |
| LIFE-3 | commande planifiée de distribution (hébergement à décider : aucun planificateur) | — | NOT_STARTED, **décision requise** |
| LIFE-4 | machine de la relance de loyer (validation obligatoire intacte) | tests des relances | NOT_STARTED |
| LIFE-5 | statut du **bail** : champ ajouté, rempli depuis les dates, migration réversible et rejouable ; aucune ligne existante modifiée sans copie | tests des baux | NOT_STARTED, **décision requise** |
| LIFE-6 | mandat, sinistre, dossier de travaux | tests existants | NOT_STARTED |
| LIFE-7 | étapes absentes (visites, candidatures, renouvellement, état des lieux de sortie, vente, archivage), une par une, **avec le métier** | — | BLOCKED : aucun entretien |
| LIFE-8 | API de transitions et de consultation | — | NOT_STARTED : attend IAM-7 et un premier consommateur (ADR-0002) |

## 6. Décisions nécessaires

1. **Quelles activités** les clients gèrent-ils réellement (location, transaction, syndic) ? Cela fixe les étapes à construire et l'endroit du réglage « activité active ».
2. **Bail** : quels états le métier reconnaît-il (préavis, tacite reconduction, renouvelé) ? Le statut ne se déduit pas toujours des dates.
3. **Planificateur** : où s'exécutent les commandes planifiées sur l'hébergeur retenu ?
4. **Étapes commerciales (7 à 10)** : dans le périmètre du produit, ou hors périmètre ? Aucune donnée ni entretien n'existe.
