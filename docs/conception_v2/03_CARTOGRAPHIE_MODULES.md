# 03 — Cartographie des 19 modules

Pour chaque application : rôle, modèles clés, fonctionnalités (routes), **maturité**, dépendances, manques. Maturité vérifiée sur le code au 22/12.

Échelle de maturité : **OPÉRATIONNEL** (routé, testé) · **AVANCÉ** (routé, logique riche, tests partiels) · **PARTIEL** (CRUD sans cœur métier) · **SQUELETTE** (modèles sans écran) · **VIDE**.

---

## Niveau 0 — Socle & gouvernance

### `core` — socle transverse · **AVANCÉ**
- **Rôle** : multi‑tenant, RBAC, audit, événements, tâches/autonomie, graphe, documents juridiques, observabilité.
- **Modèles clés** : `Organisation`, `Membre`, `RoleDefini`, `Permission`, `Invitation`, `SessionUtilisateur`, `EvenementMetier`, `LivraisonEvenement`, `Tache`, `ReglageAutonomie`, `DocumentJuridique`, `AcceptationJuridique` ; base abstraite `RattacheAUneAgence`.
- **Fonctionnalités (29 routes)** : équipe (membres/invitations/rôles/désactivation), mes‑agences (bascule), sessions (liste/fermeture), tâches (liste/autonomie/décision), maintenance, graphe (`recherche/bien/qualité/contexte`), sondes `/healthz` `/readyz` `/metrics`, acceptation CGU.
- **Dépendances** : utilisé par tous les modules métier (tenant + audit + rôles).
- **Manques** : distribution effective des événements (worker), AI Gateway non réalisé, graphe à compléter.

### `comptes` — gestion de l'organisation · **OPÉRATIONNEL**
- **Rôle** : vie de l'organisation côté utilisateur (évolution de compte, membres, transfert de propriété, invitations).
- **Modèles** : `ProfilProfessionnel`, `ProprieteOrganisation`, `EvenementCompte` (immuable).
- **Routes (8)** : évolution + application de scénario, organisation, promouvoir membre, rejoindre (jeton), quitter, transférer, révoquer invitation.

### `accounts` — comptes & authentification · **OPÉRATIONNEL (à durcir)**
- **Rôle** : inscription (3 profils : particulier, pro, entreprise), connexion, déconnexion, réinitialisation mot de passe, ré‑acceptation CGU.
- **Modèles** : `EntrepriseUserImmo`, `EtablissementUserImmo`, `UserImmoNoPro`, `Module`, `ConditionUser` (modèles **hérités**, nombreuses unicités globales sur SIRET/fax/tél).
- **Routes (15)**. **À durcir** : MFA, limitation des tentatives (présente mais par‑processus), unicité e‑mail en base.

### `identites` — identités fédérées · **OPÉRATIONNEL (fournisseurs à brancher)**
- **Rôle** : OAuth2/OIDC (connexion/inscription, liaison/déliaison, ré‑authentification) via Authlib.
- **Modèles** : `IdentiteExterne` (fournisseur+sujet uniques), `FluxAuthentification` (state/nonce/PKCE, expirations), `EvenementIdentite` (immuable, journal anti‑rejeu).
- **Routes (8)**. Sécurité soignée (empreintes, anti‑rejeu). **Manque** : fournisseurs réels (Google/Microsoft/France Connect) à configurer et prouver.

### `profils` — profil utilisateur · **OPÉRATIONNEL**
- **Modèle** : `ProfilUtilisateur` (coordonnées, type d'activité, langue, statut). Couche `services`.
- **Routes (3)** : informations personnelles, profil professionnel, compléter.

### `abonnements` — SaaS billing · **OPÉRATIONNEL (paiement manuel)**
- **Rôle** : plans, quotas, fonctionnalités, cycle de vie d'abonnement, paiements, changement de formule.
- **Modèles** : `Plan`, `QuotaPlan`, `FonctionnalitePlan`, `Abonnement` (états : essai/actif/impayé/suspendu/résilié), `EvenementAbonnement` (immuable), `PaiementRecu` (idempotent par fournisseur+référence), `ChangementFormule` (immuable, proratisation).
- **Services** : `catalogue_offres`, `cycle_de_vie`, `consommation`, `droits`, `formule`, `paiement` (fournisseurs **enfichables** D‑SAAS‑1), `compteurs`.
- **Routes (4 offre + webhook paiement)**. **Manque** : fournisseur de paiement réel (Stripe/▪) ; aujourd'hui paiement manuel signé.

### `audit` — journal d'audit · **OPÉRATIONNEL**
- **Modèle** : `AuditEvent` (horodatage, action, objet, résultat, détails JSON), ajout seul.
- Alimenté par `AuditContextMiddleware` et les services. 12 migrations (actions enrichies).

---

## Niveau 1 — Cœur métier immobilier

### `md_locative` — gestion locative · **AVANCÉ (cœur du produit)**
- **Rôle** : propriétaires, locataires, biens, baux, loyers, règlements, relances, portail externe, lecture assistée de bail.
- **Modèles (24)** : `FICHE_PROPRIETAIRE_locat`, `FICHE_LOCATAIRE_locat`, `FICHE_BIEN_LOCATIVE_locat`, `TYPE_BAIL`, `FICHE_CONTRAT_BAIL_locat` (avec `etat_cycle`, colocataires, dépôt de garantie), `EcheanceLoyer`, `MouvementLoyer` (immuable, idempotent), `RelanceLoyer` (niveaux, validation humaine), `DepotBail`+`ChampBailExtrait` (OCR‑ready), `EntreeLocataire`+`EtapeEntree` (workflow d'entrée), `AccesExterne`+`DroitAcces`+`DroitPiece` (portail à jetons), `HistoriqueBail` (immuable), infos extranet proprio/locataire/contact.
- **Fonctionnalités (56 routes)** : CRUD biens/types/lieux/locataires/baux ; `baux/<pk>/cycle/<operation>` (machine à états) ; échéancier + règlements + solde + quittance PDF ; relances (créer/valider/envoyer/PDF/email) ; relevés (CSV/XLSX/PDF), **trésorerie prévisionnelle**, **rentabilité**, **rapprochement** ; portail locataire/propriétaire par jeton ; dépôt de bail + confirmation des champs extraits.
- **Dépendances** : `core` (tenant/rôles/événements), `md_cptable` (écritures), `md_GED` (pièces), `md_etat_lieu`, `md_conformite`.
- **Manques** : indexation des loyers, validation juridique quittances/relances, envoi e‑mail réel (désactivé), 10+ modèles sans écran dédié.

### `md_cptable` — comptabilité · **AVANCÉ (à fiabiliser)**
- **Rôle** : plan comptable, journaux, périodes, écritures en **partie double immuables**, grand‑livre.
- **Modèles (10)** : `FICHE_CLASSE_COMPTABLE`, `FICHE_COMPTE_COMPTABLE`, `FICHE_TYPE_COMPTABILITE`, `FICHE_JOURNAL_COMPTABLE`, `FICHE_PAIEMENT_CARTE_BANCAIRE` ⚠, `OPERATION_DIVERSE` (CHECK débit XOR crédit), `PeriodeComptable` (clôture), `EcritureComptable` (immuable, extourne, idempotence), `LigneEcriture` (immuable, CHECK débit/crédit).
- **Routes (27)** : CRUD paramétrage + **grand‑livre** (global et par compte).
- ⚠ **`cle_privee` de carte en clair** → P0 sécurité (D8). Vues grasses (1 021 l.) → refactor en services.
- **Manques** : équilibre/validation de saisie bout‑en‑bout, balance, rapprochement généralisé, liaison systématique loyers↔écritures.

### `md_reg` — mandats de gestion · **OPÉRATIONNEL**
- **Modèles** : `FICHE_PROJET_MANDAT` (projet→mandat), `FICHE_AUTRE_INFOS` (honoraires HT/TVA, bases de calcul).
- **Routes (14)** : mandats + projets de mandat + propriétaires + transformation projet→mandat + impression.

### `md_etat_lieu` — états des lieux · **AVANCÉ**
- **Modèles (8)** : `FICHE_ELEMENT`/`FICHE_SOUS_ELEMENT`, `FICHE_DESCRIPTION_LOCATION`, `FICHE_REDACTION_ETAT_LIEUX` (hérité), `EtatDesLieux` (type entrée/sortie, validation), `PieceEtatDesLieux`, `PhotoEtatDesLieux` (empreinte unique par pièce), `ReserveEtatDesLieux` (levée).
- **Routes (7)** : états d'un bail, détail, valider, export CSV, pièce, photo, lever réserve.
- **Manque** : parcours mobile/photo réel à prouver, comparaison entrée/sortie.

### `md_finance` — prêts immobiliers · **PARTIEL**
- **Modèles (2)** : `FICHE_PRET_IMMOBILIER` (comptes capital/intérêt/frais/assurance), `FICHE_ECHEANCE` (tableau d'amortissement).
- **Routes (10)** : prêts, échéances, **simulation de portefeuille**. **Manque** : calcul d'amortissement fiable, `taux`/`durée` encore en texte (dette de typage).

### `md_GED` — gestion documentaire · **OPÉRATIONNEL**
- **Modèles (3)** : `FICHE_CLASSEUR` (unique par compte), `FICHE_AUTRE_USER`, `FICHE_DOCUMENT` (11 FK polymorphes vers bien/copro/proprio/contact/bail/immeuble/échéance‑conformité/autre, `RESTRICT`).
- **Stockage privé** hors web. `validators.py` présent. **Routes (10)** : classeurs + documents (CRUD + téléchargement réservé).
- **Manques** : contrôle MIME/antivirus, versioning, recherche plein‑texte, OCR.

### `md_travaux` — travaux, sinistres, interventions · **PARTIEL (legacy)**
- **Modèles (21, hérités)** : équipements (abstrait + GL/copro), `FICHE_SINISTRE`, `FICHE_INTERVENTION`, `FICHE_ORDRE_SERVICE`, `FICHE_DOSSIER_TRAVAUX`, propositions/demandes de devis (`COMMONFIELD_*`), photos, types.
- **Routes (13)** : types de travaux + dossiers + demandes de devis. **Manques** : nombreuses classes sans écran, qualité (champs `DecimalField` avec `max_length` erroné, `TextField ml=250`), à corriger/refactorer.

### `md_extranet` — extranet agence · **PARTIEL (inscription désactivée)**
- **Modèle (1)** : `FICHE_EXTRANET` (enseigne, coordonnées, logo).
- **Routes (8)** : CRUD extranet + inscription/désinscription. **Inscription volontairement désactivée** (410) pour raison de sécurité (décision D5). À reconcevoir avec jetons (comme `AccesExterne`).

### `md_conformite` — conformité & preuve · **AVANCÉ (matrice à valider)**
- **Modèles (2)** : `EcheanceConformite` (chaînage `precedente`/`suivantes`, statut, pièces GED), `RegleConformite` (versionnée, **sourcée, datée, territorialisée par `profil`**, `fictive`, période de validité) — moteur **fail‑closed**.
- **Routes (10)** : échéances CRUD + relier/détacher règle + **dossier de preuve** + marquer faite/rouvrir.
- **Manque** : contenu de la matrice **validé par un juriste** (17 brouillons non activés) ; branchement complet du moteur.

---

## Niveau 2 — Annexes & non opérationnels

### `annonces` — accueil · **OPÉRATIONNEL (minimal)**
- 0 modèle. Route unique `accueil` : tableau de bord d'échéances réelles (mandats, prêts, travaux, conformité).

### `md_syndic` — copropriété · **SQUELETTE / GELÉ**
- 2 modèles triviaux (`FICHE_COPROPRIETAIRE`, `FICHE_COPROPRIETE` : un `name`). **Non routé.** Ne pas commercialiser.

### `md_transaction` — transaction · **VIDE / GELÉ**
- 0 modèle, non routé. Invariant stratégique : hors périmètre tant qu'aucun GO.

---

## Synthèse de maturité

| Module | Modèles | Routes | Maturité | Décision |
|---|---:|---:|---|---|
| core | 18 | 29 | AVANCÉ | CONSERVER + compléter |
| comptes | 4 | 8 | OPÉRATIONNEL | CONSERVER |
| accounts | 5 | 15 | OPÉRATIONNEL | CORRIGER (durcir) |
| identites | 6 | 8 | OPÉRATIONNEL | CONSERVER (brancher fournisseurs) |
| profils | 5 | 3 | OPÉRATIONNEL | CONSERVER |
| abonnements | 8 | 4+webhook | OPÉRATIONNEL | CONSERVER (paiement réel) |
| audit | 4 | 0 | OPÉRATIONNEL | CONSERVER |
| md_locative | 24 | 56 | AVANCÉ | CONSERVER + fiabiliser |
| md_cptable | 10 | 27 | AVANCÉ | CORRIGER (sécurité) + REFACTOR |
| md_reg | 2 | 14 | OPÉRATIONNEL | CONSERVER |
| md_etat_lieu | 8 | 7 | AVANCÉ | CONSERVER + parcours mobile |
| md_finance | 2 | 10 | PARTIEL | CORRIGER (amortissement, typage) |
| md_GED | 3 | 10 | OPÉRATIONNEL | CONSERVER + MIME/antivirus |
| md_conformite | 2 | 10 | AVANCÉ | AJOUTER (matrice juriste) |
| md_travaux | 21 | 13 | PARTIEL | CORRIGER + REFACTOR legacy |
| md_extranet | 1 | 8 | PARTIEL | RECONCEVOIR (jetons) |
| annonces | 0 | 1 | OPÉRATIONNEL | CONSERVER (factoriser) |
| md_syndic | 2 | 0 | SQUELETTE | GELER |
| md_transaction | 0 | 0 | VIDE | GELER |
