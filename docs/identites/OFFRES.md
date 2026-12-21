# Offres, quotas et abonnement — décisions

Moteur étendu dans l'app existante `abonnements` (aucun second système). Distinctions : **type de compte** (attribut d'Organisation, autre chantier) ≠ **offre souscrite** (`Plan` via `Abonnement`, rattaché à l'agence, jamais à l'utilisateur) ≠ **fonctionnalités** (`FonctionnalitePlan`) ≠ **quotas** (`QuotaPlan`) ≠ **droits** (`droits_fonctionnels`).

## Catalogue (`abonnements/catalogue_offres.py`, commande `semer_offres`)
Personnel / Professionnel / Équipe / Entreprise, avec quotas `utilisateurs`, `agences`, `stockage_mo`, `documents` et fonctionnalités. **Les prix (0 / 29 / 79 / 199 € par mois, Decimal) sont PROVISOIRES** (D-SAAS-1 : prix non décidés) : à valider avant mise en vente. La commande est additive et idempotente et ne modifie jamais un plan existant ; elle n'est pas lancée par une migration, pour ne pas faire apparaître de prix en production sans décision. Un plan = `famille`, `rang` (ordre montée/descente), `preavis_jours`.

## Changement de formule (`abonnements/formule.py`)
- `evaluer` : lecture seule. Montée = frais au prorata du mois civil restant (Decimal, arrondi au centime) ; en essai : sans frais. Descente : dépassements de quotas listés, fonctionnalités perdues listées, jamais de suppression ; avec dépassement ou perte, la formule actuelle court jusqu'à la fin du préavis (`Plan.preavis_jours`, 30 par défaut) puis la nouvelle s'applique (`Abonnement.plan_suivant[_le]`, appliqué paresseusement et sous verrou par `services._abonnement`). Sans dépassement : immédiat. Pas de remboursement calculé en descente.
- `appliquer` : atomique, verrou sur l'agence puis l'abonnement, clé d'idempotence unique (`ChangementFormule.cle`), journal immuable `ChangementFormule` + `EvenementAbonnement`, e-mail récapitulatif après commit (`send_mail`, échec journalisé). Gérant de l'agence uniquement (`equipe.gerer`). Sans abonnement : la première formule choisie crée un essai.
- **Aucun paiement réel ni simulé** : un montant dû est enregistré `a_regler`, l'écran et l'e-mail le disent ; aucun `PaiementRecu` n'est créé. Rapprocher un paiement reçu d'un changement reste à faire.

## Quotas
Compteurs : `utilisateurs` (existant), `documents` (existant), `agences` (agences où les gérants de l'agence sont gérants), `stockage_mo` (octets des fichiers GED, arrondis au Mo). Application : invitations (existant) ; dépôt d'un nouveau document en GED (`verifier_depot`, refus lisible dans le formulaire, rien de stocké). Lecture et téléchargement ne sont jamais bloqués. Pas de point de création d'une 2ᵉ agence dans l'application : `agences` est mesuré et affiché, non appliqué (à brancher quand ce parcours existera).

## Cycle de vie
Suspension : exploitant seul (`changer_statut`). Résiliation et renouvellement : gérant (`cycle_de_vie.py`), verrouillés, idempotents, journalisés. **Décision du 2026-12-21 : résilié = lecture seule** (avant : fermé 402) ; l'essai terminé reste fermé. Un renouvellement n'enregistre aucun paiement.

## Droits fonctionnels (`abonnements/droits.py`)
`droits_fonctionnels(user, organisation, jour)` = fonctionnalités du plan ∩ permissions du rôle dans cette agence ; jamais le nom de l'offre. Refus par défaut (anonyme, inactif, étranger à l'agence, fonctionnalité non cartographiée dans `FONCTIONNALITES_PERMISSIONS`). Lecture seule : seules les permissions de lecture. Accès fermé : rien. Sans abonnement : toutes les fonctionnalités cartographiées selon le rôle. Le code existant n'appelle pas encore cette couche (à brancher écran par écran).

## Écran
`/abonnement/` (`offre_abonnement`), POST `abonnement/changer/`, `resilier/`, `renouveler/` : CSRF, case de confirmation explicite. Intégration au registre `sections_du_compte` : à faire à la fusion (lien vers `offre_abonnement`).

## Tests
`test_changement_formule`, `test_ecran_offre`, `test_quotas_depot`, `test_cycle_vie_droits` ; `test_balayage_inter_comptes` exclut `Plan` (catalogue commun, pas une donnée d'agence). La concurrence réelle ne s'exécute que sur PostgreSQL.
