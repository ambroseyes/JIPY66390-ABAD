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

## 6. Exigences complémentaires du 2026-12-01 (CONCEPTION UNIQUEMENT : aucun code, `CADRE_IA.md` § 4 non levé)

Rien ici n'est construit. Tout reste soumis à la signature du cadre (`docs/ops/CADRE_IA.md` § 2 et § 5).

### 6.1 Adaptateurs de fournisseurs et routage

Un fournisseur est un **adaptateur** qui déclare : capacités (génération, classification, extraction, vision, transcription, vectorisation), **lieu de traitement** (local, Union européenne, hors Union), classes de données admises, délai maximal. La passerelle ne dépend d'aucun fournisseur : plusieurs adaptateurs par capacité, **chaîne de repli** ordonnée, et un refus net quand aucun adaptateur n'est admis.

| Donnée | Routage |
|---|---|
| sensible (personne, bail, montant nominatif) | **local seulement** ; sinon refus (jamais un envoi « masqué » à un service extérieur sans décision 4 et 5 du cadre) |
| minimisée par liste blanche de champs (décision 4) | fournisseur du lieu admis par la décision 2 |
| fictive (jeu d'essai) | tout adaptateur, pour l'évaluation (décision 9) |

**Local ou nuage** : critères à mesurer, pas à supposer. Confidentialité (le local gagne par construction), coût (**non chiffré** : aucun volume réel), performance (**non mesurée** : aucun jeu d'essai). La décision est reportée à l'évaluation du § 2 décision 9.

### 6.2 Appel : ce que la passerelle fait, dans cet ordre

permission (`peut`, agence comprise) → cas d'usage déclaré → agence activée **et cadre signé** → plafond mensuel (appels, coût) → prompt versionné rendu avec variables autorisées entourées de délimiteurs → minimisation (liste blanche, masquage) → cache **propre à l'agence** → appel avec délai, nouvelles tentatives, repli → **validation de la sortie par schéma** (une sortie non conforme est rejetée, jamais « corrigée ») → journal. La sortie est une **proposition** : la passerelle n'exécute jamais un outil.

**Journal d'appel** (`AppelIA`, immuable) : agence, acteur, capacité, fournisseur, modèle **épinglé**, version du prompt, empreinte de l'entrée et de la sortie, volume et coût **déclarés par le fournisseur**, durée, repli utilisé, statut, décision humaine. **Jamais le contenu** (décision 6 du cadre) : l'empreinte permet de prouver sans conserver.

### 6.3 RAG : le contrôle d'accès se décide à la lecture

| Étape | Règle |
|---|---|
| Ingestion et analyse | formats pris en charge **explicites** ; un PDF ou un fichier Word demande une bibliothèque non installée (décision à prendre) ; un format non pris en charge est refusé, jamais deviné |
| Découpage | déterministe, empreinte par fragment (une mise à jour ne réindexe que ce qui change) |
| Index | **un index par agence** ; aucun fragment n'est partagé entre agences ; les vecteurs sont des données personnelles et suivent les mêmes règles de lieu |
| Recherche | candidats par l'index, puis **vérification des droits sur la source EN DIRECT** (jamais une copie des droits mémorisée) ; un document supprimé ou devenu inaccessible ne sort jamais |
| Citations | chaque affirmation cite (source, fragment, position) ; sans source, pas de réponse |
| Suppression | supprimer la source supprime ses fragments ; la suppression d'une agence supprime son index |
| Reclassement | seulement s'il améliore une mesure sur le jeu d'essai (décision 9) |

**Première étape sans fournisseur** : une recherche lexicale dans le périmètre de l'agence existe déjà (`core/recherche.py`) ; un index lexical avec citations peut être construit **sans aucune IA**.

### 6.4 Agents : aucun tant qu'aucune capacité mesurable n'est prouvée

Un agent n'est admis que s'il a (1) **un objectif et une mesure opérationnelle** (par exemple : part des champs de facture exacts après relecture humaine, minutes gagnées par dossier), (2) des **outils autorisés par liste**, (3) les droits de l'utilisateur qui le lance, jamais plus, (4) des **limites** (étapes, durée, coût), (5) une **trace** de chaque étape, (6) pour tout outil sensible, une **proposition** passant par le moteur de tâches (`core/taches.py`, approbation humaine à deux niveaux). **Aucun agent n'est construit** avant qu'un cas d'usage validé par le terrain porte une mesure de ce type : un agent sans mesure est décoratif.

### 6.5 Menaces et contrôles (chaque ligne a un test déterministe prévu)

| Menace | Contrôle | Test prévu |
|---|---|---|
| Injection de prompt (dans un document, un e-mail) | le contenu extérieur est une **donnée** entre délimiteurs échappés, jamais une instruction ; sortie validée par schéma ; aucun outil exécuté | corpus d'attaques fictives : la sortie ne déclenche aucune action |
| Fuite de données | liste blanche de champs, masquage, local pour le sensible | marqueurs fictifs : un marqueur retrouvé dans la requête simulée est un échec |
| Accès inter-agences | cache, index et journal par agence ; droits revérifiés à la lecture | deux agences, même requête : aucun contenu croisé |
| Abus d'outil | liste d'outils par cas d'usage ; outil sensible = proposition | un outil hors liste est refusé et journalisé |
| Exécution non autorisée | la passerelle n'exécute rien ; permission et cadre signé vérifiés avant tout appel | appel sans droit ou sans cadre : refus journalisé, aucun appel sortant |
| Hallucination | sortie par schéma, citations obligatoires pour le RAG, chiffres calculés par des services déterministes, jamais par le modèle | sortie hors schéma ou sans source : rejetée |
| Extraction de secrets | aucun secret dans un prompt ; clé dans le coffre de l'hébergeur ; masquage des motifs de secrets | prompt contenant un faux secret : refusé |
| Action irréversible | jamais automatique ; validation humaine | tentative d'outil irréversible : proposition seulement |

### 6.6 Ordre de construction **après signature**

AIG-1 passerelle **désactivée** (permissions, cas d'usage, quotas, journal, cache, prompts versionnés, validation de sortie, aucun adaptateur) → AIG-2 index lexical avec citations et droits à la lecture → AIG-3 premier adaptateur **local** sur jeu d'essai fictif → AIG-4 adaptateurs externes, si la décision 2 l'autorise → AIG-5 agents, un par capacité mesurée.
**Capacités demandées mais non fournissables sans décision** : OCR, vision et transcription (aucun moteur choisi) ; vectorisation et recherche sémantique (aucun modèle, lieu à décider) ; LLM de résumé et de classement.
