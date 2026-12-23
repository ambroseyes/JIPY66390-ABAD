# 18 — Sécurité financière et intégrité des prix (SEC-14) ; webhooks et paiement (SEC-15, partie paiement)

Périmètre : logique financière et webhooks. L'autorisation par objet des vues et la RLS PostgreSQL sont traitées ailleurs.
Matrice : `matrices/financial_vulnerabilities.csv`. **Le paiement réel n'existe pas (il est simulé) : rien ci-dessous ne prouve qu'un paiement réel est sécurisé.**

## 1. Inventaire des montants : qui calcule quoi

| Montant | Calculé / validé par le serveur | Valeur du navigateur | Preuve |
|---|---|---|---|
| Échéance de loyer (`EcheanceLoyer.montant`, loyer, charges) | Générée par `loyers.generer_echeances` depuis le bail ; contraintes base : ≥ 0, total = loyer + charges (±0,005) | Aucune (pas de champ) | contraintes modèle |
| Règlement de loyer | `enregistrer_reglement` : Decimal strict, 2 décimales, > 0, pas de trop-perçu (reste recalculé sous verrou), pas de date future ; cumul varie dans la même transaction que le journal | Montant saisi = intention de règlement, borné par le reste dû serveur ; cumul, reste, statut jamais postés | tests/test_reglements_journal.py |
| Restitution du dépôt | `montant_retenu = dépôt − restitué` calculé ; restitué ≤ dépôt | seul le restitué est saisi | forms_cycle / cycle_bail |
| Frais de changement de formule | `formule.evaluer` (prix du plan en base) | `frais`, `prix`, `remise`, `statut`, `reglement`… postés : ignorés | `ChangementDeFormuleSansPrixClientTests` (garde, passait déjà) |
| Montant de paiement d'abonnement | Prix du plan lu en base, comparé à la notification | Aucun écran ne l'accepte ; la notification signée est comparée | tests/test_webhook_paiement_securise.py |
| Total d'échéance de prêt | **Corrigé (FIN-01)** : capital + intérêts + assurance | ignoré | test_securite_financiere |
| Écritures comptables | équilibre exact en Decimal, immuables, extourne | lignes saisies, validées | tests/test_grand_livre.py |
| Travaux (devis/factures : HT, TVA, TTC, acomptes) | modèles à contraintes ≥ 0 | **aucun formulaire ni vue n'écrit ces champs** (grep) : NOT APPLICABLE aujourd'hui | — |
| Honoraires/taux (md_reg) | validateurs ≥ 0, taux 0–100 | saisie de référentiel, pas de calcul | — |

Devise : EUR implicite pour les loyers (aucune conversion). Abonnements : devise attendue `ABONNEMENTS_DEVISE` (défaut EUR), vérifiée. Arrondi : aucun arrondi silencieux — plus de deux décimales refusées (règlements) ; les calculs de rentabilité arrondissent en `ROUND_HALF_UP` au centime (`rentabilite.py`).

## 2. Fiches de vulnérabilité

### FIN-01 — Total d'échéance de prêt posté par le navigateur
- **Composant** : md_finance, échéancier de prêt. **Fichier** : `md_finance/forms.py`. **Criticité** : moyenne.
- **Preuve initiale (assainie)** : POST d'une échéance avec capital 700, intérêts 300, assurance 25,50 et `echeance=1` : enregistré tel quel (1,000 au lieu de 1025,500).
- **Impact** : totaux et indicateurs fondés sur `echeance` falsifiables ou incohérents avec leurs composantes.
- **Cause racine** : champ saisi, jamais recalculé.
- **Correction** : `TotalCalculeParLeServeur` — le total est capital + intérêts + assurance, le champ peut être omis, une valeur négative postée reste refusée, une somme qui déborde la colonne est une erreur de formulaire. Fichiers : `md_finance/forms.py`, `tests/test_loan_amounts.py` (test « plus grand montant » adapté : la somme doit tenir dans la colonne).
- **Tests** : `tests/test_securite_financiere.py::TotalDEcheanceDePretTests` — RED 4 échecs (1,000 ≠ 1025,500 ; 200 ≠ 302 ; …), GREEN après correction.
- **Risque résiduel** : l'administration Django et les imports par script n'appliquent pas la règle (pas de contrainte de base, des données existantes pouvant être incohérentes). `capital_restant` reste saisi (tableau d'amortissement de la banque, source externe).
- **Statut** : FIXED AND VERIFIED.

### FIN-02 — Charges et dépôt de garantie sans contrainte de base
- **Fichier** : `md_locative/models.py`, migration `0019_contraintes_montants_positifs`. **Criticité** : moyenne.
- **Preuve initiale** : création d'un bail avec `charges_mensuelles=-0.01` ou `depot_garantie=-0.01` hors formulaire : acceptée (seul le loyer avait une contrainte).
- **Impact** : une échéance de montant négatif ou un dépôt négatif par un chemin autre que le formulaire (OCR, avenant, admin, script).
- **Correction** : `CheckConstraint` ≥ 0 sur les deux champs. Migration réversible, non destructive ; **elle échoue (bruyamment) si des lignes négatives existent déjà** : à contrôler avant déploiement.
- **Tests** : `ContraintesDeBailTests` — RED (IntegrityError non levée, 2 sous-tests), GREEN ; migration appliquée sous PostgreSQL 16 jetable.
- **Statut** : FIXED AND VERIFIED (non déployé).

### FIN-03 — Prix de module négatif possible
- **Fichier** : `accounts/models.py` (fichier partagé : une ligne `constraints`), migration `accounts/0008`. **Criticité** : faible (saisie réservée à l'administration ; aucun usage de facturation trouvé).
- **Correction** : `CheckConstraint(prix >= 0)`. **Test** : `PrixDeModuleTests` RED puis GREEN. **Statut** : FIXED AND VERIFIED.

### WH-01 / WH-02 / WH-03 — Notification de paiement (socle webhook)
- **Fichiers** : `abonnements/paiement.py`, `abonnements/models.py` (docstring seulement), `tests/test_paiements.py` (corps signés enrichis de `emis_le`).
- **Existant avant** : route sans session, HMAC-SHA256 en temps constant, secret vide = refus, taille bornée, idempotence par (fournisseur, référence) unique, verrou de ligne sur l'abonnement.
- **Défauts** : (WH-01) aucun contrôle du montant ni de la devise : une notification signée « 0,01 € » activait un abonnement à 49,90 € ; (WH-02) aucun horodatage, donc aucune fenêtre anti-rejeu (une notification signée volée restait valable indéfiniment) ; (WH-03) une référence déjà traitée renvoyait silencieusement l'ancien paiement même si le montant ou l'abonnement différaient.
- **Correction** : `emis_le` signé et obligatoire, fenêtre `ABONNEMENTS_WEBHOOK_TOLERANCE_SECONDES` (300 s par défaut, futur refusé, booléens/NaN/infini refusés) ; montant attendu = `plan.prix_mensuel` lu en base, devise = `ABONNEMENTS_DEVISE` (EUR) ; rejeu accepté seulement si abonnement, montant et devise sont identiques ; réponses 400 sans détail.
- **Registre des événements traités** : la table `PaiementRecu` (contrainte unique fournisseur + référence) tient ce rôle ; les notifications refusées ne sont pas enregistrées (elles sont journalisées).
- **Bénéficiaire** : l'abonnement désigné doit exister ; un paiement pour un abonnement suspendu/résilié est enregistré sans le rouvrir (décision de l'exploitant, existante).
- **Redirection navigateur** : aucune route de retour ne valide un paiement ; test de non-régression sur les écrans d'abonnement.
- **Tests** : `tests/test_webhook_paiement_securise.py` (16 tests : non authentifié, mauvais secret, rejeu exact idempotent, rejeu avec autre montant, périmé, futur, sans horodatage, horodatage invalide, 5 montants faux, devise, bénéficiaire inconnu, prix serveur modifié, service direct, redirection, comparaison à temps constant, secret vide). RED : 19 échecs ; GREEN : 79 tests des modules abonnements/paiements OK (SQLite) et 52 sous PostgreSQL.
- **Risque résiduel** : le montant attendu est le prix mensuel du plan ; un paiement annuel, prorata ou frais de changement de formule serait refusé tant que la politique de facturation n'est pas décidée (décision humaine). Aucun adaptateur de prestataire réel (signature propre à Stripe, etc.) n'est vérifié. Le secret est en variable d'environnement ; sa rotation n'est pas automatisée.
- **Statut** : FIXED AND VERIFIED pour le socle avec fournisseur factice ; BLOCKED pour tout paiement réel.

### FIN-04 — Règlement de loyer non relié au grand livre (DB-01)
- **Décision humaine d'architecture (non modifiée).** Impact sécurité : tant que le règlement ne crée pas d'écriture, aucun risque de double écriture comptable par rejeu, mais le grand livre ne reflète pas les encaissements et ne peut pas servir de contrôle croisé contre une fraude ou une erreur sur `MouvementLoyer`. Quand il sera branché : réutiliser la clé d'idempotence du règlement comme clé de l'écriture, dans la même transaction et sous le même verrou d'échéance, et extourner (jamais modifier) lors d'une annulation.
- **Statut** : NOT FIXED — décision attendue.

### FIN-06 — `is_regle` et `capital_restant` d'une échéance de prêt
- Saisis par l'utilisateur de l'agence sur un échéancier de suivi ; aucun montant ni règlement n'en dépend côté serveur. **Statut** : NOT APPLICABLE (si l'on veut un statut dérivé d'un paiement, c'est une décision produit).

### Compléments après relecture indépendante

- **Collision de migration** : `md_locative/0019_contraintes_montants_positifs` porte le même numéro que la migration 0019 de la branche « fichiers ». Elle n'est volontairement PAS renumérotée ici ; la résolution (renumérotation ou migration de fusion) est faite à la fusion par le coordinateur. `accounts/0008_contraintes_montants_positifs` : même vigilance si une autre branche ajoute une 0008.
- **Migrations de contraintes (FIN-02, FIN-03)** : chaque migration commence par une opération `RunPython` réversible (inverse : `noop`), en lecture seule, qui refuse la migration avec un message clair (table, nombre de lignes, aucune valeur, « Aucune donnée n'a été modifiée ») si des montants négatifs existent. Les données ne sont jamais corrigées par la migration (décision métier). Tests : `tests/test_migration_contraintes_montants.py` — RED : message illisible (`CHECK constraint failed: bail_charges_positives`) ; GREEN : message clair. **Vérification à lancer avant déploiement** (SQL, lecture seule) :
  - `SELECT count(*) FROM md_locative_fiche_contrat_bail_locat WHERE charges_mensuelles < 0 OR depot_garantie < 0;`
  - `SELECT count(*) FROM accounts_module WHERE prix < 0;`
  Les deux doivent renvoyer 0. Prouvé sous SQLite ; sous PostgreSQL voir la section « Preuves » plus bas.
- **Trace des refus (WH-01)** : le modèle `NotificationRefusee` (migration additive `abonnements/0006_notification_refusee`, réversible, immuable) enregistre, pour une notification **authentifiée** refusée sur son contenu : fournisseur, référence, abonnement désigné, montant et devise reçus, motif (`montant_inattendu`, `devise_inattendue`, `reference_rejouee_incoherente`, `abonnement_inconnu`), horodatage. Jamais la signature, le corps brut ni les en-têtes. Les notifications non authentifiées ne sont pas tracées en base (anti-remplissage), seulement journalisées. Le refus (400) reste le comportement par défaut ; la trace est écrite hors de la transaction annulée, et une panne d'écriture de la trace ne masque pas le refus.
- **Cas légitimes aujourd'hui refusés — décision à prendre, non élargie** : paiement annuel, prorata, frais de changement de formule (`ChangementFormule.frais`), prix du plan modifié entre l'émission et la réception, remises, avoir/remboursement. Chacun demande une règle de montant attendu explicite (qui la fixe, d'où vient-elle) ; tant qu'elle n'existe pas, le refus et sa trace permettent le rapprochement manuel.
- **Horodatage démesuré** : `emis_le` = 10^400 levait `OverflowError` (500) ; maintenant 400 (RED/GREEN réels, `test_a_gigantic_integer_timestamp_is_a_400_not_a_500`).
- **Limite de test** : `test_the_comparison_of_signatures_goes_through_compare_digest` prouve l'appel à `hmac.compare_digest`, pas le temps constant lui-même (non mesurable de façon stable).
- **Test de prêt** : le test « plus grand montant » est réécrit (la somme doit tenir dans la colonne) et un test vérifie chaque composante seule à son maximum, avec le total serveur égal à ce maximum.

## 3. Atomicité, idempotence, concurrence

- Règlement : `transaction.atomic` + `select_for_update` sur l'échéance ; clé d'idempotence unique (échéance, clé) ; contraintes base : pas de trop-perçu, montant ≥ 0, une annulation par règlement.
- Numérotation d'écritures : `Max()+1` sous verrou du journal + contrainte unique (journal, numéro) (DB-09). Pas de contrôle de continuité (trous) : à décider si une comptabilité légale est visée.
- Tests `tests/test_concurrence_financiere.py` (PostgreSQL 16 jetable, port 55441, 6 fils derrière une barrière) : double clic même clé = 1 mouvement, 5 rejeux, 0 erreur ; même notification reçue 6 fois = 1 paiement, 1 événement, abonnement actif ; 6 écritures en parallèle = numéros 1 à 6 sans doublon. Verts.
- **Sensibilité des tests (mutation)** : retrait du `select_for_update` du règlement : le test échoue (IntegrityError) — le test est sensible. Retrait du verrou du journal ou de l'abonnement : **le test reste vert** (la contrainte unique et le repli `IntegrityError` rattrapent, ou la course n'a pas eu lieu) : la sensibilité de ces deux tests n'est pas prouvée. Sous SQLite ces tests sont ignorés.
- RED sur le code d'origine : non obtenu pour la concurrence, le code existant était déjà correct ; on ne prétend donc pas à un défaut corrigé, seulement à une garantie vérifiée.

## 4. Réconciliation (existant)

- `md_locative.reglements.rapprocher` : compare, par échéance, le cumul au net du journal ; lecture seule, distingue « antérieur au journal » et « écart ». `releve` : encaissé / annulé / net avec lignes.
- Abonnements : `PaiementRecu` conserve montant, devise, référence, date ; aucun rapprochement avec un relevé de prestataire, aucune facture (hors périmètre tant que le paiement est simulé).
- Grand livre : balance et contrôle d'équilibre à la clôture ; pas de rapprochement bancaire (DB-01).

## 5. Ce qui n'est pas prouvé

Paiement réel ; prestataire réel ; sensibilité des tests de concurrence du grand livre et de la notification ; comportement de la migration sur des données de production contenant des négatifs ; `makemigrations --check` signale des écarts préexistants sur le modèle `User` (hors périmètre, non causés par ces changements).

## 6. Preuves (PostgreSQL 16 jetable, détruit après usage)

62 tests verts sous PostgreSQL : migrations de contraintes avec données négatives (message clair), webhook, trace des refus, concurrence (règlement, notification, numérotation), paiements. Non prouvé : migrations sur des données de production ; sensibilité des tests de concurrence du grand livre et de la notification (voir §3).
