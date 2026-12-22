# 04 — Modèle de données (agrégats, ERD, invariants, machines à états)

Référence champ‑par‑champ : `05_DICTIONNAIRE_DONNEES.md`. Arêtes brutes : `_catalogues/relations.md`. Vue physique : `06_STRUCTURE_BASE_DONNEES.md`.

## 1. Agrégats (frontières de cohérence)

| Agrégat | Racine | Entités rattachées | Invariant principal |
|---|---|---|---|
| **Organisation / accès** | `Organisation` | `Membre`, `RoleDefini`, `Permission`, `Invitation`, `SessionUtilisateur` | une adhésion par (user, organisation) ; rôle requis |
| **Abonnement** | `Abonnement` (1‑1 Organisation) | `Plan`, `QuotaPlan`, `FonctionnalitePlan`, `PaiementRecu`, `EvenementAbonnement`, `ChangementFormule` | statut ∈ {essai, actif, impayé, suspendu, résilié} ; paiement idempotent |
| **Patrimoine** | `FICHE_BIEN_LOCATIVE_locat` | `FICHE_IMMEUBLE_locat`, `FICHE_PROPRIETAIRE_locat`, `FICHE_PRET_IMMOBILIER` | désignation unique par agence |
| **Bail** | `FICHE_CONTRAT_BAIL_locat` | `EcheanceLoyer`, `MouvementLoyer`, `RelanceLoyer`, `DepotBail`, `HistoriqueBail`, `EtatDesLieux` | référence unique par compte ; cycle en vigueur→archivé |
| **Loyer** | `EcheanceLoyer` | `MouvementLoyer` (immuable), `RelanceLoyer` | numéro unique par bail ; mouvement > 0 ; solde = Σ mouvements |
| **Comptabilité** | `EcritureComptable` (immuable) | `LigneEcriture` (immuable), `FICHE_COMPTE_COMPTABLE`, `FICHE_JOURNAL_COMPTABLE`, `PeriodeComptable` | Σ débits = Σ crédits ; numéro unique par journal ; correction par extourne |
| **Conformité** | `EcheanceConformite` | `RegleConformite` (versionnée), pièces GED | chaînage `precedente` unique ; règle sourcée/datée/territorialisée |
| **États des lieux** | `EtatDesLieux` | `PieceEtatDesLieux`, `PhotoEtatDesLieux`, `ReserveEtatDesLieux` | un EDL par (bail, type) ; photo unique par empreinte |
| **Travaux** | `FICHE_DOSSIER_TRAVAUX` / `FICHE_SINISTRE` | interventions, ordres de service, propositions, devis | référence unique par compte |
| **GED** | `FICHE_CLASSEUR` | `FICHE_DOCUMENT` (FK polymorphes) | nom unique par compte ; stockage privé |
| **Événements/tâches** | `EvenementMetier` | `LivraisonEvenement`, `Tache`, `ReglageAutonomie` | outbox ; tâche unique par (organisation, clé) |
| **Juridique** | `DocumentJuridique` | `AcceptationJuridique` (immuable) | une version par (type, langue) ; acceptation horodatée + empreinte |

## 2. ERD — Gouvernance & accès (cible = source de vérité « agence »)

```mermaid
erDiagram
    ORGANISATION ||--o{ MEMBRE : "emploie"
    USER ||--o{ MEMBRE : "adhère"
    ORGANISATION ||--o{ ROLEDEFINI : "définit"
    ROLEDEFINI }o--o{ PERMISSION : "porte"
    MEMBRE }o--|| ROLEDEFINI : "rôle agence"
    ORGANISATION ||--o{ INVITATION : "émet"
    ORGANISATION ||--|| ABONNEMENT : "souscrit"
    ABONNEMENT }o--|| PLAN : "selon"
    PLAN ||--o{ QUOTAPLAN : "limite"
    PLAN ||--o{ FONCTIONNALITEPLAN : "active"
    ABONNEMENT ||--o{ PAIEMENTRECU : "encaisse"
    USER ||--o{ SESSIONUTILISATEUR : "ouvre"
    ORGANISATION {
      string nom
      string type_compte
    }
    MEMBRE {
      string role
    }
```

## 3. ERD — Cœur locatif

```mermaid
erDiagram
    ORGANISATION ||--o{ BIEN : "détient (agence)"
    PROPRIETAIRE ||--o{ BAIL : "bailleur"
    LOCATAIRE ||--o{ BAIL : "preneur"
    LOCATAIRE }o--o{ BAIL : "colocataires"
    BIEN ||--o{ BAIL : "objet (adresse)"
    BAIL ||--o{ ECHEANCELOYER : "génère"
    ECHEANCELOYER ||--o{ MOUVEMENTLOYER : "réglée par"
    ECHEANCELOYER ||--o{ RELANCELOYER : "relancée par"
    BAIL ||--o{ DEPOTBAIL : "pièce lue (OCR)"
    DEPOTBAIL ||--o{ CHAMPBAILEXTRAIT : "propose"
    BAIL ||--o{ HISTORIQUEBAIL : "trace (immuable)"
    BAIL ||--o{ ETATDESLIEUX : "constat"
    BAIL ||--o{ ACCESEXTERNE : "portail"
    ACCESEXTERNE ||--o{ DROITACCES : "sur bail"
    ACCESEXTERNE ||--o{ DROITPIECE : "sur document"
    LOCATAIRE ||--o{ ENTREELOCATAIRE : "parcours entrée"
    ENTREELOCATAIRE ||--o{ ETAPEENTREE : "étapes"
    BAIL {
      string nature
      string etat_cycle
      decimal loyer_mensuel
      decimal charges_mensuelles
      decimal depot_garantie
    }
    MOUVEMENTLOYER {
      string sens
      decimal montant
      string cle_idempotence
    }
```

## 4. ERD — Comptabilité (partie double immuable)

```mermaid
erDiagram
    PERIODECOMPTABLE ||--o{ ECRITURECOMPTABLE : "contient"
    JOURNALCOMPTABLE ||--o{ ECRITURECOMPTABLE : "numérote"
    ECRITURECOMPTABLE ||--|{ LIGNEECRITURE : "équilibre"
    COMPTECOMPTABLE ||--o{ LIGNEECRITURE : "mouvemente"
    CLASSECOMPTABLE ||--o{ COMPTECOMPTABLE : "classe"
    ECRITURECOMPTABLE |o--|| ECRITURECOMPTABLE : "extourne (1-1)"
    ECRITURECOMPTABLE {
      int numero
      date date_ecriture
      string cle_idempotence
    }
    LIGNEECRITURE {
      decimal debit
      decimal credit
    }
```
> Invariant comptable : pour chaque `LigneEcriture`, `(debit>0 et credit=0)` **ou** `(credit>0 et debit=0)` (CHECK). L'écriture est **immuable** ; une erreur se corrige par **extourne** (`extourne_de` 1‑1). Σ débits = Σ crédits par écriture (règle de service à garantir côté écriture).

## 5. ERD — Conformité, EDL, Travaux, GED (vue condensée)

```mermaid
erDiagram
    REGLECONFORMITE ||--o{ ECHEANCECONFORMITE : "cadre (versionnée)"
    ECHEANCECONFORMITE |o--o| ECHEANCECONFORMITE : "précédente/suivante"
    ECHEANCECONFORMITE ||--o{ DOCUMENT : "preuve (GED)"
    ETATDESLIEUX ||--o{ PIECEETATDESLIEUX : "pièces"
    PIECEETATDESLIEUX ||--o{ PHOTOETATDESLIEUX : "photos"
    PIECEETATDESLIEUX ||--o{ RESERVEETATDESLIEUX : "réserves"
    SINISTRE ||--o{ INTERVENTION : "déclenche"
    DOSSIERTRAVAUX ||--o{ INTERVENTION : "planifie"
    DOSSIERTRAVAUX ||--o{ ORDRESERVICE : "émet"
    DOSSIERTRAVAUX ||--o{ PROPOSITIONTRAVAUX : "devis"
    CLASSEUR ||--o{ DOCUMENT : "range"
    DOCUMENT }o--o| BIEN : "justifie"
    DOCUMENT }o--o| BAIL : "justifie"
```

## 6. Invariants structurels vérifiés (points forts du modèle)

- **Immutabilité** (`ModeleImmuable`) sur : `EcritureComptable`, `LigneEcriture`, `MouvementLoyer`, `HistoriqueBail`, `EvenementAbonnement`, `ChangementFormule`, `EvenementCompte`, `EvenementIdentite`, `AcceptationJuridique`. → journaux non falsifiables.
- **Idempotence** : `cle_idempotence` sur `EcritureComptable`, `MouvementLoyer`, `HistoriqueBail` ; `(fournisseur, reference)` unique sur `PaiementRecu` ; `cle` sur `Tache`, `EntreeLocataire`, `ChangementFormule`.
- **Unicité par agence** : `UniqueConstraint(Lower('designation'),'organisation')` sur biens, types de bail, lieux, types de travaux → pas de collision inter‑agences sur les libellés.
- **Contraintes CHECK** (37) : débit/crédit comptable et loyer, montants positifs, périodes `debut ≤ fin`, cohérence rôle/cible (`AccesExterne`), statuts bornés (`Abonnement`, `ReglageAutonomie`).
- **Suppression protégée** : `PROTECT`/`RESTRICT` sur les entités portant une valeur comptable ou juridique (écritures, périodes, pièces, baux, échéances).

## 7. Machines à états (cycles de vie)

**Bail — `FICHE_CONTRAT_BAIL_locat.etat_cycle`** (`editable=False`, piloté par service via route `baux/<pk>/cycle/<operation>`, tracé dans `HistoriqueBail` immuable) :
```
en_vigueur → sorti → depot_restitue → archive
```

**Loyer (statut calculé)** : `À venir → En cours → Partiel → Réglé` / `En retard` (dérivé des `MouvementLoyer`, jamais stocké brut).

**Mouvement de loyer — `sens`** : `Règlement` | `Annulation` (une annulation référence le mouvement annulé en 1‑1).

**Relance — `RelanceLoyer.statut`** : `brouillon → envoyee` (proposée automatiquement → validée par un humain → envoyée). Niveau unique par échéance.

**Dépôt de bail (OCR) — `DepotBail.statut`** : `Déposé → Lu (valeurs à relire)` ou `Lecture automatique indisponible (saisie manuelle)`. Les champs extraits : `ChampBailExtrait.statut` = `À confirmer → Confirmé` | `Rejeté` (validation humaine obligatoire).

**Entrée locataire — `EntreeLocataire.etat`** : `En cours → Terminée` | `Abandonnée` ; étapes `EtapeEntree.etat` = `En attente → Faite` | `À reprendre`.

**Abonnement — `Abonnement.statut`** (CHECK) : `essai → actif → impayé → suspendu → résilié` (+ `plan_suivant` pour changement différé).

**Conformité — `EcheanceConformite.statut`** : à faire → faite / rouverte, avec chaînage `precedente`→`suivantes` (une seule suivante par échéance, contrainte conditionnelle).

**État des lieux — `EtatDesLieux`** : `type ∈ {entrée, sortie}`, `etat` brouillon → **validé** (`valide_le`, `valide_par`). Réserves : `ReserveEtatDesLieux.statut` ouverte → levée (`motif_levee`).

**Tâche (autonomie) — `core.Tache.statut`** + `niveau` (réglé par `ReglageAutonomie` par action) : proposée → (validation humaine si `risque_eleve`) → planifiée → exécutée / échec (tentatives bornées, `max_tentatives`).

## 8. Remarques de qualité du modèle (à traiter)

- `md_travaux` : plusieurs `DecimalField(max_length=250)` (incohérent — `max_digits`/`decimal_places` attendus) et `TextField(max_length=250)` ; `reference_devis`/`libelle` en `unique` global au lieu de par agence.
- `md_finance` : `taux_interet` en Decimal OK mais `duree_pret` en `CharField` (devrait être durée/mois) ; typage à fiabiliser.
- `md_cptable` : `FICHE_PAIEMENT_CARTE_BANCAIRE.cle_privee`/`cle_public` en `CharField` clair → **à chiffrer ou retirer** (P0).
- Tables **globales sans tenant** (`FICHE_IMMEUBLE_locat`, `FICHE_CONTACT_locat`, `FICHE_FOURNISSEUR`, `FICHE_LOCATION_locat`, `FICHE_COPROPRIETE`) → à rattacher à l'agence (migration, décision D3 : données de production ?).
- Faute de nommage héritée `desigantion`/`adress`/`iscription` conservée (renommer = migration).
