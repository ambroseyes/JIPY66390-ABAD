# 09 — User stories (par persona)

Format : « En tant que **P**, je veux **…**, afin de **…** » + critères d'acceptation (CA). Les stories reflètent les routes et contraintes **réelles** ; les stories PROPOSÉES sont marquées. Les identifiants `US-xx` servent de référence pour le PRD (`11`) et les use cases (`10`).

## Personas

| Code | Persona | Fondé sur |
|---|---|---|
| **GER** | Gérant d'agence (propriétaire du compte agence) | `core.Role=gerant`, `ProprieteOrganisation` |
| **COL** | Collaborateur (gestionnaire) | `core.Role=collaborateur` |
| **LEC** | Lecture seule | `core.Role=lecture_seule` |
| **PROP** | Propriétaire bailleur (portail externe) | `AccesExterne(role=proprietaire)` |
| **LOC** | Locataire (portail externe) | `AccesExterne(role=locataire)` |
| **ADM** | Administrateur plateforme / SaaS | `abonnements`, super‑admin |
| Types d'activité | agence, administrateur de biens, gestionnaire locatif, bailleur, promoteur, artisan | `profils.TypeActivite` |

---

## Épopée A — Compte, organisation & accès

- **US‑A1 (GER)** — créer mon agence en m'inscrivant (particulier / pro / entreprise), afin de démarrer. **CA** : 3 parcours d'inscription ; une `Organisation` est créée ; je deviens `gerant`. *(accounts, comptes)*
- **US‑A2 (GER)** — inviter un collaborateur par e‑mail avec un rôle, afin de déléguer. **CA** : invitation à jeton haché, expirable, révocable ; acceptation crée un `Membre`; audit `INVITATION_*`. *(core: equipe_inviter)*
- **US‑A3 (GER)** — définir des rôles personnalisés et leurs permissions, afin d'ajuster les droits. **CA** : `RoleDefini` par organisation, permissions M2M ; rôles système protégés. *(core: equipe_roles)*
- **US‑A4 (COL)** — basculer entre plusieurs agences dont je suis membre, afin de travailler sur la bonne. **CA** : `mes-agences/choisir` fixe l'agence active en session. *(core: mes_agences)*
- **US‑A5 (GER)** — transférer la propriété de l'organisation / promouvoir / désactiver un membre, afin de gérer l'équipe. **CA** : transfert tracé (`EvenementCompte` immuable) ; audit. *(comptes)*
- **US‑A6 (tous)** — voir et fermer mes sessions ouvertes, afin de sécuriser mon compte. **CA** : liste `SessionUtilisateur`, fermeture unitaire / des autres. *(core: sessions)*
- **US‑A7 (tous)** — me connecter via un fournisseur externe (OAuth/OIDC) et lier/délier une méthode, afin de simplifier l'accès. **CA** : anti‑rejeu (state/nonce/PKCE), journal `EvenementIdentite`. *(identites)* — *fournisseurs réels à brancher.*
- **US‑A8 (tous)** — ré‑accepter les CGU lors d'une nouvelle version, afin de rester conforme. **CA** : `ReacceptationMiddleware` force l'acceptation ; `AcceptationJuridique` immuable (empreinte). *(core)*

## Épopée B — Abonnement SaaS

- **US‑B1 (GER)** — souscrire/choisir une formule et voir mes quotas, afin d'utiliser la plateforme. **CA** : `Abonnement` 1‑1 organisation ; `QuotaPlan`/`FonctionnalitePlan` ; essai borné. *(abonnements)*
- **US‑B2 (GER)** — changer de formule (montée/descente) avec proratisation, afin d'adapter mon offre. **CA** : `ChangementFormule` immuable (frais, dépassements, fonctionnalités activées/désactivées). 
- **US‑B3 (GER)** — payer et voir mes paiements, afin de rester actif. **CA** : `PaiementRecu` idempotent ; webhook signé ; statut d'abonnement mis à jour. — *fournisseur réel à brancher (aujourd'hui manuel).*
- **US‑B4 (ADM)** — définir les plans/quotas/fonctionnalités, afin de piloter l'offre. *(abonnements, admin)*

## Épopée C — Patrimoine & mandats

- **US‑C1 (GER/COL)** — gérer propriétaires, biens, immeubles, lieux, types de bail, afin de structurer le patrimoine. **CA** : unicité des libellés **par agence** ; CRUD. *(md_locative, md_reg)*
- **US‑C2 (GER/COL)** — créer un mandat de gestion (projet → mandat) avec honoraires, afin de cadrer la relation. **CA** : numéro unique par compte ; transformation projet→mandat ; impression. *(md_reg)*
- **US‑C3 (GER/COL)** — suivre les prêts immobiliers et leurs échéanciers, afin de gérer le financement. **CA** : prêt + échéances ; simulation portefeuille. *(md_finance)* — *amortissement à fiabiliser.*

## Épopée D — Baux & loyers (cœur)

- **US‑D1 (GER/COL)** — créer un bail (nature, loyer, charges, dépôt, colocataires) et le faire évoluer dans son cycle de vie, afin de piloter la location. **CA** : `etat_cycle` en_vigueur→sorti→depot_restitue→archive ; transitions tracées (`HistoriqueBail` immuable). *(md_locative)*
- **US‑D2 (GER/COL)** — générer l'échéancier de loyers, afin d'automatiser le suivi. **CA** : `EcheanceLoyer` numérotées, uniques par bail. 
- **US‑D3 (GER/COL)** — enregistrer un règlement et éditer la quittance, afin de justifier le paiement. **CA** : `MouvementLoyer` immuable idempotent ; solde recalculé ; quittance PDF ; audit `REGLEMENT_LOYER`.
- **US‑D4 (GER/COL)** — annuler un règlement sans altérer l'historique. **CA** : mouvement d'`Annulation` lié en 1‑1 ; aucune suppression destructive.
- **US‑D5 (GER/COL)** — produire des relevés (CSV/XLSX/PDF), la trésorerie prévisionnelle, la rentabilité et un rapprochement, afin de piloter financièrement. **CA** : exports réels ; le **taux d'encaissement n'est pas présenté comme un rendement**. 
- **US‑D6 (GER/COL)** — relancer un impayé par niveaux, après validation, afin de recouvrer. **CA** : `RelanceLoyer` proposée → validée → envoyée ; PDF + e‑mail (*envoi réel à activer*).
- **US‑D7 (GER/COL)** — déposer un bail signé et faire relire les champs extraits, afin de fiabiliser la saisie. **CA** : `DepotBail`/`ChampBailExtrait` ; confirmation humaine obligatoire. *(OCR différé)*
- **US‑D8 (GER/COL)** — piloter l'entrée d'un locataire par étapes, afin de ne rien oublier. **CA** : `EntreeLocataire`/`EtapeEntree` ; états bornés.

## Épopée E — États des lieux

- **US‑E1 (GER/COL)** — réaliser un EDL d'entrée/sortie par pièces avec photos, afin de constater l'état. **CA** : un EDL par (bail, type) ; photos uniques par empreinte ; validation. *(md_etat_lieu)*
- **US‑E2 (GER/COL)** — lever les réserves d'un EDL avec motif, afin de clôturer. **CA** : `ReserveEtatDesLieux` ouverte→levée. 
- **US‑E3 (GER/COL)** — exporter l'EDL (CSV), afin de l'archiver. **CA** : export réel. — *comparaison entrée/sortie : PROPOSÉE.*

## Épopée F — GED & documents

- **US‑F1 (GER/COL)** — classer des documents privés par classeur et les rattacher à un bien/bail/propriétaire…, afin de centraliser. **CA** : stockage privé hors web ; téléchargement réservé ; nom unique par compte. *(md_GED)*
- **US‑F2 (GER/COL)** — téléverser un document avec contrôle de format, afin d'éviter les fichiers malveillants. **CA** : `validators.py`. — *contrôle MIME/antivirus : PROPOSÉ.*
- **US‑F3 (PROP/LOC)** — consulter mes documents via le portail, afin d'accéder à mes pièces. **CA** : accès borné par `DroitPiece`.

## Épopée G — Conformité & preuve

- **US‑G1 (GER/COL)** — suivre des échéances de conformité et joindre les preuves, afin d'être en règle. **CA** : `EcheanceConformite` + pièces GED ; chaînage de la suivante. *(md_conformite)*
- **US‑G2 (GER/COL)** — relier une échéance à une règle sourcée/datée/territorialisée, afin de tracer la base légale. **CA** : `RegleConformite` versionnée ; moteur **fail‑closed** (matrice vide tant que non validée).
- **US‑G3 (GER)** — produire un dossier de preuve d'une échéance, afin de justifier auprès d'un tiers. **CA** : route `dossier-preuve`. — *contenu juridique à valider par un juriste.*

## Épopée H — Travaux & sinistres

- **US‑H1 (GER/COL)** — ouvrir un dossier de travaux / déclarer un sinistre, afin de suivre l'intervention. **CA** : `FICHE_DOSSIER_TRAVAUX`/`FICHE_SINISTRE` ; référence unique par compte. *(md_travaux)*
- **US‑H2 (GER/COL)** — demander des devis, enregistrer des propositions et émettre un ordre de service, afin de piloter les coûts. **CA** : propositions HT/TVA/TTC ; OS montant ≥ 0. — *plusieurs écrans PROPOSÉS (modèles sans vue).*

## Épopée I — Comptabilité

- **US‑I1 (GER/COL)** — paramétrer plan/classes/journaux/types/périodes, afin d'organiser la compta. **CA** : unicités par compte ; périodes `debut ≤ fin`, clôturables. *(md_cptable)*
- **US‑I2 (GER/COL)** — saisir des écritures équilibrées et consulter le grand‑livre, afin de tenir les comptes. **CA** : `EcritureComptable`/`LigneEcriture` immuables ; débit XOR crédit ; numéro unique par journal ; correction par extourne.
- **US‑I3 (GER/COL)** — rapprocher les loyers encaissés et les écritures, afin de fiabiliser. — *liaison bout‑en‑bout PROPOSÉE.*

## Épopée J — Portail externe

- **US‑J1 (LOC)** — accéder sans mot de passe via un lien sécurisé à mes quittances et documents, afin de suivre ma location. **CA** : `AccesExterne` jeton haché, expirable, révocable ; périmètre borné. *(md_locative portail)*
- **US‑J2 (PROP)** — consulter l'état de mes biens gérés, afin de suivre la gestion. **CA** : accès borné par `DroitAcces`.

## Épopée K — Pilotage & accueil

- **US‑K1 (tous)** — voir un tableau de bord d'échéances réelles (mandats, prêts, travaux, conformité), afin de prioriser. **CA** : données réelles, **aucune donnée inventée**. *(annonces)*
- **US‑K2 (GER)** — exploiter le graphe métier (rechercher un bien, voir son contexte, la qualité des données), afin de comprendre les dépendances. **CA** : routes `/graphe/*`. *(core)* — *à compléter.*
- **US‑K3 (GER)** — régler le niveau d'autonomie des actions et valider les tâches à risque, afin de garder le contrôle. **CA** : `ReglageAutonomie`/`Tache` ; validation humaine pour `risque_eleve`. *(core)*

## Épopées GELÉES (ne pas promettre)
- **Syndic / copropriété** (`md_syndic`), **Transaction** (`md_transaction`), **saisonnier**, **IA opérationnelle** : non disponibles → présentées en roadmap uniquement.
