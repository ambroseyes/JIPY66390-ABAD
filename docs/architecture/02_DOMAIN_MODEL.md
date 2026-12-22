> **Historique (bandeau ajouté le 22/12/2026).** Modèle **cible** proposé le 24/11/2026, non un état du code. Il ne décrit pas l'existant : 102 modèles concrets sont réalisés au 22/12/2026 (commit `0b4d8d9`), dont `core.Organisation` et `core.Membre`. Écart entre cette cible et le code non revérifié entité par entité (**non vérifié**). Pour l'existant : `docs/conception_v2/04_MODELE_DONNEES.md`, `docs/conception_v2/05_DICTIONNAIRE_DONNEES.md` et `docs/transformation/01_ARCHITECTURE_AS_IS.md`.

# 02 — Modèle de domaine cible

Date : 24 novembre 2026 · Statut : **PROPOSÉ**. Le modèle cible est un **point d'arrivée progressif** : chaque entité n'est créée que lorsque son module est engagé (cf. `ROADMAP.md`). Les entités des modules gelés ou conditionnels sont esquissées pour fixer les frontières, pas pour être construites maintenant.

## 1. Diagramme de données (cible)

```mermaid
erDiagram
    ORGANISATION ||--o{ AGENCE : "possède"
    ORGANISATION ||--o{ MEMBRE : "emploie"
    UTILISATEUR ||--o{ MEMBRE : "est"
    ROLE ||--o{ MEMBRE : "attribué à"
    ORGANISATION ||--o{ PORTEFEUILLE : "gère"
    AGENCE ||--o{ PORTEFEUILLE : "rattache"
    PORTEFEUILLE ||--o{ BIEN : "contient"
    BIEN ||--o{ BIEN : "se compose de (immeuble, lot)"
    PARTIE ||--o{ PROPRIETE : "détient"
    BIEN ||--o{ PROPRIETE : "est détenu"
    PARTIE ||--o{ MANDAT : "mandant"
    BIEN ||--o{ MANDAT : "objet"
    BIEN ||--o{ BAIL : "loué par"
    PARTIE ||--o{ BAIL : "locataire ou bailleur"
    BAIL ||--o{ OCCUPATION : "produit"
    BAIL ||--o{ ECHEANCE : "génère"
    MANDAT ||--o{ ECHEANCE : "génère"
    ECRITURE ||--|{ LIGNE_ECRITURE : "se compose de"
    COMPTE ||--o{ LIGNE_ECRITURE : "reçoit"
    BAIL ||--o{ ECRITURE : "facture"
    DOCUMENT }o--o{ BIEN : "justifie"
    DOCUMENT }o--o{ BAIL : "justifie"
    DOCUMENT }o--o{ MANDAT : "justifie"
    BIEN ||--o{ INCIDENT : "subit"
    INCIDENT ||--o{ INTERVENTION : "déclenche"
    PRESTATAIRE ||--o{ INTERVENTION : "réalise"
    INTERVENTION ||--o{ ECRITURE : "coûte"
    ORGANISATION ||--o{ EVENEMENT : "émet"
    ORGANISATION ||--o{ AUDIT_EVENT : "trace"
    MEMBRE ||--o{ AUDIT_EVENT : "agit"

    ORGANISATION { uuid id string nom string statut }
    MEMBRE { uuid id string statut datetime revoque_le }
    ROLE { uuid id string code json permissions }
    BIEN { uuid id string type string reference }
    PARTIE { uuid id string type string nom string siret string telephone }
    MANDAT { uuid id string numero date debut date fin string statut }
    BAIL { uuid id string reference date debut date fin string statut }
    ECRITURE { uuid id date date_comptable string statut }
    LIGNE_ECRITURE { uuid id decimal debit decimal credit }
    ECHEANCE { uuid id date echeance string type string statut }
    DOCUMENT { uuid id string categorie string sensibilite }
    EVENEMENT { uuid id string type json charge datetime emis_le }
    AUDIT_EVENT { uuid id string action string objet datetime date }
```

Choix de modélisation (alignés sur les règles de la mission « données ») : montants en `DecimalField` ; SIRET, SIREN, téléphone, IBAN, références de contrat en `CharField` avec validation ; identifiants techniques en UUID ; chaque table métier porte `organisation` (sauf référentiels globaux) ; `created_at` / `updated_at` partout ; **soft delete** seulement pour les objets à valeur légale (mandat, bail, document) ; unicités **par organisation** ; les écritures comptables sont **immuables** une fois validées (correction par contre-passation).

## 2. Agrégats et règles d'intégrité

| Agrégat (racine) | Contient | Règles d'intégrité |
|---|---|---|
| `Organisation` | agences, membres, portefeuilles | un membre actif par couple (utilisateur, organisation) ; révocation sans suppression ; au moins un propriétaire d'organisation |
| `Bien` | lots et sous-biens | arbre sans cycle ; un bien appartient à un seul portefeuille à un instant donné |
| `Partie` | coordonnées, rôles | SIRET et téléphone validés comme identifiants, jamais comme nombres ; une même personne n'est pas dupliquée dans une organisation (détection de doublons) |
| `Mandat` | échéances | numéro unique par organisation ; période sans chevauchement sur un même bien pour un même type de mandat |
| `Bail` | occupations, échéances | un seul bail actif par lot et période ; dates cohérentes ; loyer en décimal |
| `Ecriture` | lignes débit et crédit | somme des débits égale somme des crédits ; période ouverte ; immuable après validation |
| `Incident` | interventions, coûts | un incident est lié à un bien ; une intervention clôturée a ses preuves |
| `Document` | liens vers biens, baux, mandats | fichier privé ; type et taille validés ; sensibilité renseignée |

## 3. Événements métier (catalogue initial, PROPOSÉ)

`MembreInvité` · `MembreRévoqué` · `RôleModifié` · `BienCréé` · `MandatCréé` · `MandatExpirant` · `BailSigné` · `BailExpirant` · `EchéanceApprochée` · `EchéanceManquée` · `DocumentDéposé` · `DocumentTéléchargé` · `ÉcritureValidée` · `IncidentDéclaré` · `InterventionClôturée`.
Un événement est un **fait passé**, immuable, porteur de l'identifiant d'organisation. Aucune action sensible ne dépend d'un événement sans validation (cf. `05_EVENTS_ARCHITECTURE.md`).

## 4. Source de vérité par information

| Information | Source de vérité | Les autres modules |
|---|---|---|
| Identité, rôles, appartenance | `iam` | lisent, ne copient pas |
| Bien et rattachement à un portefeuille | `portfolio` | référencent par identifiant |
| Personne ou société (propriétaire, locataire, prestataire) | `parties` | référencent par identifiant ; pas de nom ni de téléphone recopiés |
| Mandat, bail | `leasing` | `finance` et `compliance` en dérivent des échéances |
| Écriture, solde | `finance` | `analytics` lit |
| Document et sa sensibilité | `documents` | les autres stockent un lien, jamais le fichier |
| Échéance réglementaire | `compliance` (règle sourcée) | `automation` déclenche ; ne recalcule pas |
| Qui a fait quoi, quand | `audit` | non modifiable |

## 5. Correspondance avec l'existant (stratégie d'étranglement)

| Existant | Cible | Remarque |
|---|---|---|
| `FICHE_PROPRIETAIRE_locat` | `Partie` (rôle propriétaire) | porte déjà `user` et une unicité `(user, email)` : base de la migration |
| `FICHE_PROJET_MANDAT`, `FICHE_AUTRE_INFOS` | `Mandat` | module testé : conservé tel quel, rattaché à l'organisation en Phase 2 |
| `FICHE_CLASSEUR`, `FICHE_DOCUMENT` | `Document` | module testé ; liaisons à 6 clés étrangères en `DO_NOTHING` à revoir |
| `FICHE_COMPTE_COMPTABLE`, `FICHE_JOURNAL_COMPTABLE`, `OPERATION_DIVERSE` | `Compte`, `Ecriture`, `LigneEcriture` | `debit` et `credit` en texte aujourd'hui : conversion en décimal, puis équilibre |
| `FICHE_PRET_IMMOBILIER`, `FICHE_ECHEANCE` | `finance` (prêt) | périmètre à confirmer |
| `FICHE_DOSSIER_TRAVAUX` et 14 modèles sans vue | `Incident`, `Intervention`, `Prestataire` | conservés ; seule la partie utilisée est migrée |
| `FICHE_EXTRANET` et `*_EXTRANET` | `communications` ou portail (conditionnel) | inscription cassée aujourd'hui (S5) |
| `auth.User` et profils | `Utilisateur` et `Membre` | décision D6 |

## 6. Limites

Ce modèle n'a pas été confronté à des données réelles (décision D3 : existence de données de production inconnue). Les règles comptables sont **esquissées** : aucune conformité n'est affirmée ; elles demandent une analyse métier et réglementaire avant toute implémentation.
