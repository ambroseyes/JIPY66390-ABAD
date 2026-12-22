# 08 — Interactions & flux

## 1. Carte des dépendances inter‑modules

```mermaid
flowchart TD
    subgraph Socle
      core[core: tenant/rôles/événements/tâches/graphe]
      audit[audit]
      abonnements[abonnements]
      identites[identites]
    end
    subgraph Métier
      locative[md_locative]
      cptable[md_cptable]
      finance[md_finance]
      edl[md_etat_lieu]
      ged[md_GED]
      conformite[md_conformite]
      travaux[md_travaux]
      reg[md_reg]
      extranet[md_extranet]
    end
    accounts --> core
    comptes --> core
    profils --> core
    identites --> accounts
    abonnements --> core
    locative --> core
    locative --> cptable
    locative --> ged
    locative --> edl
    locative --> conformite
    cptable --> core
    finance --> cptable
    edl --> locative
    conformite --> ged
    travaux --> locative
    reg --> locative
    extranet --> locative
    core -. événements .-> audit
    Métier -. actions sensibles .-> audit
    Métier -. middleware .-> abonnements
```

**Lecture** : `core` est le hub (tenant, rôles, événements, audit) ; `md_locative` est le cœur fonctionnel qui orchestre comptabilité, GED, EDL et conformité. Chaque action sensible passe par l'audit et par la garde d'abonnement.

## 2. Flux d'une requête HTTP (chaîne de contrôle)

```mermaid
sequenceDiagram
    actor U as Utilisateur
    participant MW as Middlewares
    participant V as Vue (app métier)
    participant S as Service/Policy
    participant DB as PostgreSQL
    participant A as Audit
    U->>MW: requête authentifiée
    MW->>MW: Security · Session · CSRF · Auth
    MW->>MW: AgenceActive (tenant courant)
    MW->>MW: Abonnement (quota/statut)
    MW->>MW: Rôles + Réacceptation CGU
    MW->>V: requête enrichie (agence, rôles)
    V->>S: cas d'usage (vérif. permission serveur)
    S->>DB: lecture/écriture filtrée par organisation
    S->>A: journalise l'action sensible (ajout seul)
    V-->>U: réponse (HTML / PDF / CSV)
```

## 3. Règlement d'un loyer → quittance

```mermaid
sequenceDiagram
    actor G as Gérant
    participant V as md_locative (enregistrer_reglement)
    participant E as EcheanceLoyer
    participant M as MouvementLoyer (immuable)
    participant C as md_cptable (écriture)
    participant A as Audit
    G->>V: POST loyers/<pk>/reglement (montant, date)
    V->>M: crée MouvementLoyer(sens=Règlement, cle_idempotence)
    Note over M: rejet si clé déjà vue (idempotent)
    V->>E: recalcule le solde (Σ mouvements)
    V->>C: (cible) écriture comptable équilibrée
    V->>A: REGLEMENT_LOYER
    G->>V: GET loyers/<pk>/quittance.pdf
    V-->>G: quittance PDF (ReportLab)
```
> Correction : on ne modifie jamais un mouvement ; on crée une **Annulation** (`sens=Annulation`, référence 1‑1 au mouvement annulé).

## 4. Cycle de vie du bail (sortie)

```mermaid
sequenceDiagram
    actor G as Gérant
    participant V as md_locative (operation_bail)
    participant B as FICHE_CONTRAT_BAIL_locat
    participant H as HistoriqueBail (immuable)
    participant EDL as md_etat_lieu
    G->>V: POST baux/<pk>/cycle/sortir
    V->>B: etat_cycle: en_vigueur → sorti
    V->>H: trace transition (avant/après, idempotent)
    G->>EDL: EDL de sortie (pièces, photos, réserves)
    EDL->>EDL: validation (valide_le)
    G->>V: POST cycle/restituer-depot (retenues)
    V->>B: etat_cycle: sorti → depot_restitue
    V->>H: trace montant_restitue / montant_retenu
    G->>V: cycle/archiver → archive
```

## 5. Relance de loyer impayé (validation humaine)

```mermaid
sequenceDiagram
    participant Auto as Proposition auto
    actor G as Gérant
    participant R as RelanceLoyer
    participant Mail as E-mail
    participant A as Audit
    Auto->>R: crée relance niveau N (statut=brouillon, proposee_automatiquement)
    G->>R: valider (validee_par, validee_le)
    G->>R: GET relance.pdf (courrier)
    G->>Mail: POST relance/email (envoi réel — aujourd'hui désactivé)
    R->>R: statut → envoyee
    R->>A: RELANCE_LOYER
```
> Garde‑fou : une relance **ne part jamais automatiquement** ; proposition → validation humaine → envoi.

## 6. Lecture assistée d'un bail (OCR‑ready)

```mermaid
sequenceDiagram
    actor G as Gérant
    participant V as md_locative (depot_bail)
    participant D as DepotBail
    participant OCR as Moteur (différé)
    participant Ch as ChampBailExtrait
    G->>V: POST baux/<pk>/depot (fichier)
    V->>D: DepotBail(statut=Déposé, empreinte)
    D->>OCR: extraction (si moteur dispo)
    alt moteur présent
      OCR->>Ch: champs proposés (valeur, page, confiance, statut=À confirmer)
      D->>D: statut = Lu (valeurs à relire)
    else moteur absent
      D->>D: statut = Lecture indisponible (saisie manuelle)
    end
    G->>Ch: confirmer/rejeter chaque champ (valeur_confirmee)
    Note over Ch: jamais d'écriture directe du bail sans validation humaine (ADR-0016)
```

## 7. Événements métier (table de sortie / outbox)

```mermaid
sequenceDiagram
    participant S as Service métier
    participant DB as Transaction
    participant Ev as EvenementMetier
    participant W as Worker (distribution)
    participant L as LivraisonEvenement
    S->>DB: modifie l'entité métier
    S->>Ev: émet EvenementMetier (même transaction)
    Note over Ev: index evenement_metier_a_distribuer
    W->>Ev: lit les événements non distribués
    W->>L: livre à chaque abonné (tentatives, derniere_erreur)
    W->>Ev: marque distribue_le
```
> ADR‑0007. Le worker de distribution est à **câbler/éprouver** (aujourd'hui l'outbox est écrite ; la consommation est partielle).

## 8. Tâche avec niveau d'autonomie

```mermaid
sequenceDiagram
    participant Ev as Événement/Déclencheur
    participant T as core.Tache
    participant RA as ReglageAutonomie (par action+agence)
    actor H as Humain
    participant Ex as Exécuteur
    Ev->>T: crée Tache (code_action, risque_eleve, cle unique/agence)
    T->>RA: lit le niveau d'autonomie de l'action
    alt niveau = suggestion / risque élevé
      T->>H: attend validation (echeance_validation)
      H->>T: valide (validee_par)
    end
    T->>Ex: exécution (execution_prevue_le, tentatives ≤ max)
    Ex->>T: terminée / échec (derniere_erreur)
```
> Fondation d'IA gouvernée **avant** l'IA : chaque automatisation a un niveau réglable et une validation humaine possible (ADR‑0012).

## 9. Portail externe (locataire / propriétaire, par jeton)

```mermaid
sequenceDiagram
    actor Ext as Locataire/Propriétaire
    participant V as md_locative (portail)
    participant Ac as AccesExterne (jeton_hash)
    participant Dr as DroitAcces / DroitPiece
    Ext->>V: GET portail/<jeton>
    V->>Ac: vérifie empreinte du jeton, expiration, révocation
    V->>Dr: borne l'accès (baux autorisés, pièces autorisées)
    V-->>Ext: documents/quittances autorisés uniquement
```
> Accès externe **sans mot de passe** : jeton haché, expirable, révocable, périmètre borné par bail et par pièce. Modèle à réutiliser pour reconcevoir l'inscription extranet (actuellement désactivée).
