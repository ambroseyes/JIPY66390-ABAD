# 06 — AI Gateway

Date : 24 novembre 2026 · Statut : **PROPOSÉ ; réalisation DIFFÉRÉE** (ADR-0012) · aucun code modifié.
**Pourquoi différée.** Le projet ne contient **aucune donnée à exploiter** (invariant stratégique : « moteur de données qui apprennent » différé) et la fondation (isolation, rôles, audit) n'existe pas. Ce document fixe l'**interface** et les **garde-fous**, pour que le jour venu l'IA entre par une porte unique et contrôlée plutôt que par des appels dispersés.

## 1. Conditions préalables (toutes requises)

1. Isolation par organisation **prouvée** par des tests (Phase 1 et 2).
2. Piste d'audit en place (Phase 3).
3. MOD-00 en production chez un pilote et **données propres** (Phase 5).
4. Cas d'usage retenus avec le terrain (entretiens) : l'IA résout un problème **mesuré**, pas supposé.
5. Décision sur le fournisseur et le lieu de traitement (RGPD, UE).

## 2. Architecture

```mermaid
flowchart LR
    SVC[Service métier] -->|demande typée| GW[AI Gateway]
    subgraph GW[AI Gateway]
        POL[Politique : cas d'usage autorisé ? niveau d'autonomie ?]
        RED[Minimisation et masquage des données personnelles]
        RTE[Routage : fournisseur, modèle, coût maximal]
        LOG[Journal : demande, version du modèle, résultat, décision humaine]
        EVA[Évaluation : jeux de contrôle, dérive]
    end
    GW --> LOC[Modèle local - par défaut pour les données sensibles]
    GW --> EXT[Fournisseur externe UE - sur décision, données minimisées]
    GW -->|proposition + explication| HUM[Validation humaine]
    HUM --> SVC
    GW --> AUD[AuditEvent]
```

## 3. Règles de la passerelle

| Règle | Contenu |
|---|---|
| **Porte unique** | aucun module n'appelle un modèle directement ; tout passe par la passerelle |
| **Cas d'usage déclarés** | un cas d'usage est une entrée de configuration (nom, finalité, données autorisées, niveau d'autonomie maximal, fournisseurs admis) ; hors liste, refus |
| **Minimisation** | seules les données nécessaires partent ; masquage des identifiants personnels avant envoi à un fournisseur externe ; **jamais de secret** |
| **Recommandation, pas commande** | la passerelle renvoie une **proposition explicable** (sources, éléments utilisés, niveau de confiance) ; elle ne modifie jamais une donnée par elle-même |
| **Validation humaine** | obligatoire pour toute action financière, juridique, irréversible ou sensible ; selon niveau pour le reste (cf. `05_EVENTS_ARCHITECTURE.md` §5) |
| **Traçabilité** | chaque appel journalisé : cas d'usage, organisation, acteur, version du modèle, données minimisées (empreinte), résultat, décision humaine, coût |
| **Isolation** | aucune donnée d'une organisation n'alimente le contexte d'une autre ; pas d'apprentissage inter-organisations sans accord explicite |
| **Coûts** | plafond par organisation et par cas d'usage, alerte et coupure ; à chiffrer dans la limite du budget du projet |
| **Évaluation** | jeux de cas de contrôle versionnés ; mesure de la qualité avant mise en service et après chaque changement de modèle |
| **Repli** | si le service est indisponible, le processus continue **sans** IA (jamais bloquant) |

## 4. Cas d'usage candidats (PROPOSÉ, à valider par les entretiens)

| Cas | Niveau maximal | Remarque |
|---|---|---|
| Extraction de champs depuis un document déposé (bail, mandat, diagnostic) | ASSISTÉ | l'humain valide les champs ; s'appuie sur la GED |
| Classement et nommage de documents | AUTOMATIQUE (réversible, sans enjeu) | après validation sur échantillon |
| Détection d'incohérences (dates, montants, pièces manquantes) | ASSISTÉ | **règles déterministes d'abord** ; l'IA ne remplace pas une règle sourcée |
| Brouillon de relance ou de réponse | SEMI-AUTOMATIQUE | envoi après validation |
| Tri et priorisation d'incidents | ASSISTÉ | proposer une priorité, jamais décider |
| Recherche en langage naturel dans le patrimoine | ASSISTÉ | lecture seule, dans le périmètre de l'utilisateur |

**Interdits** : décision de conformité réglementaire, validation d'une écriture comptable, envoi automatique d'un acte juridique, tout traitement sans cas d'usage déclaré.

## 5. Ce que la passerelle n'est pas

Un moteur d'apprentissage sur les données des clients ; un remplaçant des règles de MOD-00 (qui restent **déterministes, datées, sourcées, fail-closed**) ; un contournement des permissions (la passerelle appelle les services avec l'identité et le périmètre de l'utilisateur).
