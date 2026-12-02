# 09 — Property Intelligence Graph : état réel, évaluation de l'architecture, modèle canonique

Date : 1er décembre 2026. Complète `ADR-0013` et `02_DOMAIN_MODEL.md`. Preuves : **[V]** exécuté ou introspecté le 2026-12-01 · **[R]** relevé par lecture du code · **[NON MESURÉ]** non exécuté, aucune donnée réelle n'existe.

## 1. Ce que le code permet réellement aujourd'hui

Relevé par introspection du registre de modèles Django [V] : **65 modèles** dans nos applications. Les nœuds les plus référencés : `auth.User` (31 références), `FICHE_PROPRIETAIRE_locat` (8), `FICHE_SINISTRE` (8), `FICHE_BIEN_LOCATIVE_locat` (7), `FICHE_DOSSIER_TRAVAUX` (6), `FICHE_COMPTE_COMPTABLE` (5), `FICHE_FOURNISSEUR` (5).

### 1.1 Liens qui existent (clés étrangères relevées)

```mermaid
flowchart LR
    PROP[Propriétaire] --- BAIL[Bail]
    LOC[Locataire] --- BAIL
    BAIL --> ECH[Échéance de loyer] --> REL[Relance]
    MAND[Projet de mandat] --> PROP
    DOS[Dossier de travaux] --> PROP & BIEN[Bien] & LOCATION[Location]
    SIN[Sinistre] --> PROP & BIEN & LOCATION
    INT[Intervention] --> DOS & SIN & OS[Ordre de service]
    INT -.lieu.-> BIEN & IMM[Immeuble] & LOC
    OS --> DOS & SIN
    PRET[Prêt] --> BIEN & IMM & COPRO[Copropriété] & PROP
    DOC[Document GED] --> BIEN & IMM & COPRO & PROP & CONT[Contact] & BAIL & ECHC[Échéance conformité]
    EDL[État des lieux] --> BAIL
    ECHC --> REGLE[Règle de conformité]
```

### 1.2 Liens qui **n'existent pas** (écarts, avec preuve)

| Écart | Preuve | Conséquence |
|---|---|---|
| **Aucun lien de propriété bien ↔ propriétaire** | `FICHE_BIEN_LOCATIVE_locat` n'a qu'un champ `designation` [V] | « Quels biens sont liés à un propriétaire ? » ne peut être répondu que par **déduction** (fiches qui citent les deux), jamais par une propriété affirmée |
| **Aucune hiérarchie de biens** | `FICHE_BIEN_LOCATIVE_locat`, `FICHE_IMMEUBLE_locat`, `FICHE_LOCATION_locat` : un champ de texte chacune, aucune clé étrangère entre elles [V] | immeuble → bâtiment → lot → logement impossible |
| **Le bail ne désigne pas un bien** | `FICHE_CONTRAT_BAIL_locat.adresse_du_bien` est un texte libre [V] | un bail ne peut pas être rattaché à un bien de façon fiable ; les échéances de loyer n'entrent pas dans l'historique d'un bien |
| **Les tables centrales n'ont ni compte ni agence** | `BIEN`, `IMMEUBLE`, `LOCATION`, `COPROPRIETE`, `COPROPRIETAIRE`, `FOURNISSEUR`, `CONTACT` : aucun champ `user` ou organisation [V] | le périmètre se déduit des fiches qui **référencent** ces tables ; deux agences partagent les mêmes lignes de bien (constats D3 et D4 de `DATA_QUALITY.md`) |
| **Le prestataire n'est pas rattaché à une intervention** | `FICHE_INTERVENTION` n'a pas de clé vers `FICHE_FOURNISSEUR` [V]. En revanche `md_travaux.FICHE_AUTRE_INFOS.artisan` relie un fournisseur à un **dossier de travaux** et à un **sinistre**, et porte les montants (HT, TVA, TTC, acomptes, reste à payer) ; cinq modèles référencent `FICHE_FOURNISSEUR` [V]. `FICHE_AUTRE_INFOS` n'a ni écran ni propriétaire de ligne : il n'est saisi que par l'administration Django [V : seul `md_travaux/admin.py` le cite] | le prestataire d'un dossier est **atteignable** mais non exposé par PIG-1 ; son périmètre se déduit du dossier ou du sinistre parent ; aucune donnée n'y est saisie par l'application |
| **Un document n'a pas de date** | `FICHE_DOCUMENT` : aucun champ de date [V] | il ne peut pas figurer dans une chronologie |
| **Plusieurs tables pour la même notion de « personne »** | propriétaire, locataire, contact, fournisseur, copropriétaire, et trois profils dans `accounts` [V] | une même personne ou société peut exister cinq fois sans être reconnue : « liés à une même personne » impossible aujourd'hui |

## 2. Évaluation : PostgreSQL relationnel ou base de graphe ?

**Décision : conserver ADR-0013 (relationnel, pas de Neo4j).** Raisons, tirées des données ci-dessus et non d'un principe :

1. **Profondeur faible.** Les chemins utiles sont courts : propriétaire → fiche (dossier, sinistre, prêt, document) → bien ; bien → dossier → intervention → ordre de service. Au plus 3 sauts, tous par clé étrangère. Aucune requête de parcours profond n'est nécessaire à ce jour [V : relevé des liens du § 1.1].
2. **Le vrai manque est le modèle, pas le moteur.** Aucune base de graphe ne fabriquerait un lien de propriété que les données ne contiennent pas (§ 1.2).
3. **L'isolation entre agences est déjà en relationnel** (`core.scope`) et serait à réécrire dans un second moteur.
4. **Coût d'exploitation** d'un second système à synchroniser pour un volume nul : aucune donnée réelle n'existe.

**Limite de cette évaluation : [NON MESURÉ].** Aucun volume réel, aucune mesure de temps de réponse. Les services de `core/relations.py` sont des requêtes simples ; ils n'ont pas été chronométrés. **Déclencheur de réévaluation** (inchangé) : des requêtes de parcours profond *mesurées* et non servies par PostgreSQL (requêtes récursives, index).

## 3. Modèle canonique cible (PROPOSÉ, rien n'est construit)

```mermaid
erDiagram
    ORGANISATION ||--o{ BIEN : "possède (référence unique par organisation)"
    BIEN ||--o{ BIEN : "se compose de (immeuble > bâtiment > lot)"
    PARTIE ||--o{ PROPRIETE : "détient"
    BIEN ||--o{ PROPRIETE : "est détenu (quote-part, période)"
    BIEN ||--o{ BAIL : "est loué par"
    PARTIE ||--o{ OCCUPATION : "occupe"
    BAIL ||--o{ OCCUPATION : "produit"
    BIEN ||--o{ INCIDENT : "subit"
    INCIDENT ||--o{ INTERVENTION : "déclenche"
    PARTIE ||--o{ INTERVENTION : "prestataire"
    BIEN ||--o{ DOCUMENT : "justifie"
    BIEN { string type "immeuble|batiment|lot|logement|local|terrain" string reference }
    PARTIE { string type "personne|societe" string nom string email }
    PROPRIETE { decimal quote_part date debut date fin }
```

**Principes de migration (à valider avant toute table)** : expansion puis contraction, jamais de suppression ; chaque ancienne fiche garde son identifiant et reçoit, à côté, une clé vers l'entité canonique ; remplissage **réversible** et **rejouable** ; tout rapprochement de doublons est **proposé** (rapport en lecture seule) et validé par une personne, jamais appliqué automatiquement ; aucune donnée réelle n'existe, donc chaque migration est éprouvée sur une copie jetable peuplée.

## 4. Les dix questions : ce qui est répondu, et ce qui ne l'est pas

| Question | Réponse aujourd'hui | Où |
|---|---|---|
| Quels biens sont liés à un propriétaire ? | **Partielle** : biens **déduits** des fiches qui citent les deux, avec leurs sources (`dossier_travaux`, `sinistre`, `pret`, `document`). Pas de propriété affirmée | `core.relations.biens_lies_au_proprietaire` |
| Quels contrats arrivent à échéance ? | **Hors graphe** : l'accueil (`annonces/home.py`) affiche déjà les échéances ; non rattaché à un bien | existant |
| Quels biens ont des travaux en attente ? | **Oui**, selon l'hypothèse « prévision » ou « en attente » (à confirmer) | `core.relations.travaux_en_attente` |
| Quels documents manquent ? | **Non** : exige une règle (quels documents pour quel bien) ; la matrice de conformité est en brouillon | à décider |
| Quelles propriétés présentent des risques ? | **Non** : « risque » n'est pas défini | à décider |
| Quels événements ont eu lieu sur un bien ? | **Oui**, hors documents (sans date) et hors loyers (le bail ne désigne pas de bien) | `core.relations.chronologie_du_bien` |
| Quels coûts ont été générés ? | **Partielle** : ordres de service seulement (somme décimale exacte). Existent mais **non repris** : montants HT, TTC, acomptes et reste à payer de `FICHE_AUTRE_INFOS`, prêts, honoraires, charges. Risque de **double compte** si on additionne ordres de service et `FICHE_AUTRE_INFOS` sans règle : à décider | `core.relations.cout_des_ordres_de_service` |
| Quel prestataire est intervenu ? | **Non exposé** : le lien existe au niveau du dossier et du sinistre (`FICHE_AUTRE_INFOS.artisan`, saisi seulement par l'administration), pas de l'intervention | PIG-4 |
| Quels incidents sont récurrents ? | **Non** : « récurrent » n'est pas défini (même type, même bien, sur quelle durée ?) | à décider |
| Quels biens sont liés à une même personne, société ou opération ? | **Non** : pas d'entité « partie » unique | PIG-3 (rapport de doublons) |

Toutes les fonctions : lecture seule, aucune table nouvelle, **bornées à l'agence** par l'auteur de la fiche qui référence le bien (`core.scope`), refus par défaut (anonyme, absent, propriétaire hors agence).

## 5. Plan par incrément

| # | Incrément | Statut |
|---|---|---|
| PIG-1 | services de relations en lecture seule (chronologie, coût, travaux en attente, biens d'un propriétaire), sans migration ; cet état des lieux | **TESTED** |
| PIG-2 | `Bien` canonique par organisation (arbre) et `Propriété` ; remplissage depuis les fiches existantes | NOT_STARTED, **décision requise** (voir § 6) |
| PIG-3 | rapport de doublons en lecture seule (personnes, sociétés, biens) | NOT_STARTED |
| PIG-4 | exposer le prestataire et les montants de `FICHE_AUTRE_INFOS` (lien déjà présent, sans nouvelle table) ; règle contre le double compte avec les ordres de service ; prêts et honoraires dans les coûts | NOT_STARTED, **décision requise** (quelle source fait foi pour un coût) |
| PIG-5 | API de recherche relationnelle | NOT_STARTED : attend IAM-7 (même `peut` côté serveur) et un premier consommateur (ADR-0002) |
| PIG-6 | détection d'incohérences (bail sans bien, document orphelin, dossier sans bien) | NOT_STARTED, définitions à fixer |

## 6. Décisions nécessaires avant PIG-2

1. **Une propriété a-t-elle une quote-part et une période ?** (indivision, usufruit, historique de ventes)
2. **Bail ↔ bien** : un bail désigne-t-il toujours un lot ? (aujourd'hui : une adresse en texte libre, à rapprocher d'un bien par une personne)
3. **Les biens deviennent propres à une agence** : cela retire le partage actuel des lignes de bien entre agences. Aucune donnée réelle n'existe (D3 reste ouverte) : confirmer qu'aucune ligne partagée n'est à préserver.


## 7. PIG-2 (réalisé le 2026-12-01) : graphe des relations, recherche, qualité, interface

Construit sur les liens existants, **sans nouvelle table** : `core/graphe.py` (relations et chronologie étendue), `core/recherche.py`, `core/qualite_donnees.py`, `core/views_graphe.py` et quatre pages (`/XXL-IMMO/graphe/`).

**Règle de distinction** : une relation est **confirmée** quand elle dit, à la lettre, ce que disent les liens stockés (dossier, sinistre, prêt, document, intervention, ordre de service, devis, demande d'avis, prestataire d'un devis ou d'un dossier). Elle est **suggérée** quand elle affirme plus : un propriétaire (seules des fiches qui le citent existent), un bail ou un mandat relié au bien par une adresse écrite à la main, un locataire atteint par ce bail. Une suggestion indique toujours sa source, n'est jamais enregistrée, et la page la sépare visuellement des relations confirmées.

| Mission | Réalisé |
|---|---|
| bien ↔ propriétaire, locataire, bail, mandat | **suggérées** (aucun lien stocké) |
| bien ↔ travaux, documents, incidents, prestataires, dépenses (ordres de service, prêts) | **confirmées** |
| travaux ↔ devis, incident ↔ intervention | **confirmées** (par le dossier ou le sinistre du bien) |
| bien ↔ équipements | **exclu** : la table n'a pas de propriétaire de ligne, la montrer ferait fuir des données entre agences |
| personne ↔ organisations | **non réalisé** : aucune donnée |
| chronologie centralisée | prêts, sinistres, travaux, interventions, ordres de service (confirmés) ; baux, mandats, règlements de loyer (suggérés, marqués). **Absents** : acquisitions, changements de propriétaire, inspections, notifications, décisions (aucune donnée datée et reliée au bien) ; documents (sans date) |
| recherche contextuelle | baux à échéance, incidents récurrents (par type), biens d'un prestataire, biens sans aucun document, recherche libre. **Absente** : travaux au-dessus du budget (aucun budget enregistré) ; « documents manquants » est traduite en « sans aucun document » (aucune liste de pièces attendues) |
| qualité des données | contrat sans bien, document orphelin, dossier sans bien, prêt sans rattachement, propriétaire incomplet, doublons (propriétaires, biens), dates incohérentes, statut contradictoire, références en double |

Garanties vérifiées : un bien (table globale) n'est visible que si une fiche de l'agence le cite (404 sinon) ; un propriétaire, un locataire, un bail ou un règlement d'une autre agence n'apparaît jamais, même cité par une de mes fiches ; le nombre de requêtes ne dépend pas du volume (testé de 2 à 300 fiches) ; sortie échappée ; pages en lecture seule.
Écarts connus : la navigation vers les autres fiches passe par la recherche (pas de lien direct vers chaque écran d'entité) ; le rapprochement par adresse est exact après normalisation (casse, accents, ponctuation) : « 12 rue des Lilas » et « 12 r. des Lilas » ne se rapprochent pas ; le volume testé est de quelques centaines de fiches sur SQLite, **non mesuré sur PostgreSQL ni sur des milliers de fiches**.
