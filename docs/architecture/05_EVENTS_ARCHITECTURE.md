# 05 — Architecture des événements métier

Date : 24 novembre 2026 · Statut : **PROPOSÉ** · aucun code modifié. Objectif : qu'un fait métier puisse déclencher plusieurs réactions **sans dupliquer la logique** et sans que les modules s'importent mutuellement (cf. dépendances descendantes, `01_GLOBAL_ARCHITECTURE.md` §4).

## 1. Principes

1. **Un événement est un fait passé et immuable** (`BailSigné`, jamais `SignerBail`), porteur de l'identifiant d'organisation et de l'objet concerné.
2. **Un module publie ; les autres s'abonnent.** La couche haute réagit à la couche basse ; l'inverse est interdit.
3. **Aucun courtier au départ.** Les événements sont publiés **dans la même transaction** que le changement d'état, par une **table de sortie** (transactional outbox) ; un traitement les distribue ensuite. Cela garantit : pas d'événement sans changement, pas de changement sans événement (ADR-0007).
4. **Idempotence** : un abonné peut recevoir deux fois le même événement ; il dédoublonne par l'identifiant d'événement.
5. **Les actions sensibles ne partent pas toutes seules** : un événement peut *proposer* une action ; l'exécution dépend du niveau d'autonomie et de la validation humaine (§5).

## 2. Flux

```mermaid
sequenceDiagram
    participant U as Utilisateur
    participant S as Service du module
    participant DB as PostgreSQL
    participant O as Table de sortie
    participant D as Distributeur
    participant A as Abonnés (modules, notifications, webhooks)

    U->>S: action (ex. signer un bail)
    S->>DB: changement d'état + écriture AuditEvent
    S->>O: événement (même transaction)
    Note over DB,O: tout ou rien
    D->>O: lire les événements non traités
    D->>A: distribuer (au moins une fois)
    A-->>D: accusé (ou échec : reprise avec attente croissante)
    D->>O: marquer traité
```

## 3. Enveloppe d'un événement

| Champ | Contenu |
|---|---|
| `id` | UUID, sert à dédoublonner |
| `type` | nom du fait passé, versionné (`bail.signe.v1`) |
| `organisation` | périmètre ; jamais d'événement sans organisation |
| `objet` | type et identifiant de l'objet |
| `acteur` | membre ou système |
| `emis_le` | horodatage |
| `charge` | données minimales ; **pas de donnée personnelle superflue** |
| `correlation` | identifiant qui relie la chaîne d'événements d'un même processus |

## 4. Catalogue initial (PROPOSÉ)

`MembreInvité` · `MembreRévoqué` · `RôleModifié` · `BienCréé` · `MandatCréé` · `MandatExpirant` · `BailSigné` · `BailExpirant` · `EchéanceApprochée` · `EchéanceManquée` · `DocumentDéposé` · `DocumentTéléchargé` · `ÉcritureValidée` · `IncidentDéclaré` · `InterventionClôturée`.
Les événements **temporels** (`…Expirant`, `…Approchée`) sont produits par une commande planifiée qui lit les données ; ils ne sont pas émis par les écrans.

## 5. Distribution et niveaux d'autonomie

| Niveau | Comportement | Exemples admis |
|---|---|---|
| **ASSISTÉ** | l'abonné **suggère** (tâche, brouillon, notification) ; un humain agit | rappel d'une échéance, suggestion de prestataires |
| **SEMI-AUTOMATIQUE** | l'action est préparée et **exécutée après validation humaine** | envoi d'un courrier de relance, création d'une demande de devis |
| **AUTOMATIQUE** | exécution sans intervention, **uniquement pour les actions préautorisées par l'organisation, réversibles et sans enjeu financier ni juridique** | notification interne, classement d'un document |

Les actions financières, juridiques, irréversibles ou sensibles exigent **toujours** une validation humaine, quel que soit le réglage. Le niveau est une propriété de l'**action**, configurée par l'organisation et journalisée.

## 6. Abonnés prévus

| Abonné | Réagit à | Phase |
|---|---|---|
| `audit` | tout fait sensible | 3 |
| `notifications` | échéances, invitations, incidents | après MOD-00 |
| `compliance` | `MandatCréé`, `BailSigné`, `DocumentDéposé` | 5 |
| `automation` | échéances, incidents | 7 |
| webhooks | types choisis par l'abonné | quand un abonné existe |

## 7. Garde-fous

Reprise avec attente croissante puis **file des échecs** consultable ; aucune perte silencieuse ; supervision du retard de distribution ; un abonné défaillant ne bloque pas l'émetteur ; schéma des événements versionné et testé ; **aucun événement ne contient de secret**.

## 8. Quand envisager un courtier ou une file distribuée

Seulement si la distribution en processus devient un goulot **mesuré** : volume, latence, besoin de traitement parallèle ou de livraison vers l'extérieur. La table de sortie rend ce passage possible sans changer les émetteurs (ADR-0007 et ADR-0008).
