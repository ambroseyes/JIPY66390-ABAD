# 10 — Cas d'usage détaillés

Format : acteurs, préconditions, déclencheur, flux nominal, alternatifs/exceptions, postconditions, règles. Ancrés sur les routes et contraintes réelles.

---

## UC‑01 — Créer une agence (inscription)
- **Acteur** : visiteur → Gérant. **Pré** : non connecté. **Déclencheur** : `creer-comptes/{particulier|pro|entreprise}`.
- **Nominal** : saisie du profil → création `User` + profil (`EntrepriseUserImmo`/`EtablissementUserImmo`/`UserImmoNoPro`) → création `Organisation` + `Membre(role=gerant)` + `ProprieteOrganisation` → abonnement en **essai**.
- **Exceptions** : SIRET/e‑mail déjà pris (unicité) → message ; CGU non acceptées → blocage.
- **Post** : agence active, essai démarré. **Audit** : création de compte.

## UC‑02 — Inviter et activer un membre
- **Acteur** : Gérant. **Pré** : agence active, quota de membres non dépassé.
- **Nominal** : `equipe/inviter` (e‑mail, rôle) → `Invitation`(jeton **haché**, `expire_le`) → e‑mail → l'invité ouvre `invitation/<jeton>` → `Membre` créé.
- **Alternatifs** : révoquer (`invitations/<pk>/revoquer`) ; changer rôle ; désactiver/réactiver/retirer un membre.
- **Exceptions** : jeton expiré/révoqué/déjà utilisé → refus ; quota atteint → refus (abonnement).
- **Post** : adhésion unique par (user, organisation). **Audit** : `INVITATION_ENVOYEE/ACCEPTEE/REVOQUEE`, `ROLE_MODIFIE`, `MEMBRE_*`.

## UC‑03 — Créer un bail et générer l'échéancier
- **Acteur** : Gérant/Collaborateur. **Pré** : propriétaire, locataire, bien existants dans l'agence.
- **Nominal** : `baux/ajouter` (nature, dates, loyer, charges, dépôt, colocataires) → `FICHE_CONTRAT_BAIL_locat`(`etat_cycle=en_vigueur`) → `baux/<pk>/loyers/completer` génère les `EcheanceLoyer`.
- **Exceptions** : référence de bail déjà utilisée (unique par compte) ; dates incohérentes (CHECK) → refus.
- **Post** : bail en vigueur, échéancier prêt. **Règle** : l'adresse du bien est copiée dans le bail (`adresse_du_bien`).

## UC‑04 — Enregistrer un règlement et éditer la quittance
- **Acteur** : Gérant/Collaborateur. **Pré** : échéance existante.
- **Déclencheur** : `loyers/<pk>/reglement` (montant, date).
- **Nominal** : création `MouvementLoyer(sens=Règlement, cle_idempotence)` → recalcul du solde (`solde_loyer`) → **(cible)** écriture comptable équilibrée → `loyers/<pk>/quittance.pdf`.
- **Alternatifs** : règlement partiel (statut `Partiel`) ; annulation via `supprimer-reglement` → crée un mouvement d'`Annulation` (pas de suppression réelle).
- **Exceptions** : clé d'idempotence déjà vue → aucun doublon ; montant ≤ 0 → refus (CHECK).
- **Post** : solde à jour, quittance disponible. **Audit** : `REGLEMENT_LOYER`.

## UC‑05 — Relancer un loyer impayé
- **Acteur** : système (proposition) + Gérant (validation). **Pré** : échéance en retard.
- **Nominal** : proposition `RelanceLoyer(niveau=N, statut=brouillon, proposee_automatiquement)` → le gérant **valide** (`relances/<pk>/valider`) → édite le PDF (`relance.pdf`) → envoie (`relance/email`) → `statut=envoyee`.
- **Alternatifs** : modifier, invalider (motif), supprimer, marquer envoyée manuellement.
- **Exceptions** : niveau déjà existant pour l'échéance (unique) ; envoi e‑mail désactivé → marquer envoyée hors ligne.
- **Post** : relance tracée. **Garde‑fou** : aucune relance automatique sans validation humaine. **Audit** : `RELANCE_LOYER`.

## UC‑06 — Sortie du locataire, EDL de sortie et restitution du dépôt
- **Acteur** : Gérant/Collaborateur. **Pré** : bail `en_vigueur`.
- **Nominal** : `baux/<pk>/cycle/sortir` (`→ sorti`, `HistoriqueBail`) → EDL de sortie (`md_etat_lieu` : pièces, photos, réserves, validation) → `cycle/restituer-depot` (retenues ; `→ depot_restitue`, montants restitué/retenu) → `cycle/archiver` (`→ archive`).
- **Exceptions** : EDL de sortie manquant → avertissement ; réserves non levées → à décider.
- **Post** : bail archivé, dépôt soldé, historique immuable complet.

## UC‑07 — Dépôt et lecture assistée d'un bail (OCR‑ready)
- **Acteur** : Gérant/Collaborateur. **Pré** : bail existant.
- **Nominal** : `baux/<pk>/depot` (fichier) → `DepotBail(statut=Déposé, empreinte)` → si moteur présent : `ChampBailExtrait`(valeur, page, confiance, `statut=À confirmer`) ; sinon `statut=Lecture indisponible` → le gérant **confirme/rejette** chaque champ (`champs/<pk>/confirmer`).
- **Exceptions** : même fichier (empreinte) déjà déposé → refus (unique par bail+empreinte) ; moteur absent → saisie manuelle.
- **Post** : champs validés. **Règle (ADR‑0016)** : aucune écriture directe du bail sans validation humaine.

## UC‑08 — Saisir une écriture comptable
- **Acteur** : Gérant/Collaborateur. **Pré** : période ouverte, journal et comptes paramétrés.
- **Nominal** : saisie → `EcritureComptable`(numéro unique/journal, `cle_idempotence`) + `LigneEcriture` (débit XOR crédit) → consultation `grand-livre/`.
- **Alternatifs** : correction par **extourne** (`extourne_de` 1‑1) ; clôture de période (`PeriodeComptable.statut`).
- **Exceptions** : Σ débits ≠ Σ crédits → refus (règle de service) ; ligne débit et crédit simultanés → refus (CHECK) ; écriture dans une période clôturée → refus.
- **Post** : écriture immuable au grand‑livre.

## UC‑09 — Suivre une échéance de conformité et produire la preuve
- **Acteur** : Gérant/Collaborateur. **Pré** : règle de conformité **validée** (profil/juridiction).
- **Nominal** : `echeances/ajouter` → relier à une `RegleConformite` (`regle/relier`) → joindre pièces (GED) → `faite` → échéance **suivante** chaînée → `dossier-preuve`.
- **Exceptions** : règle non validée / matrice vide → moteur **fail‑closed** (ne déclare rien conforme) ; déjà une suivante (contrainte conditionnelle) → refus.
- **Post** : échéance documentée, preuve générée. **Règle** : l'IA peut signaler une pièce manquante mais ne déclare jamais seule un dossier conforme.

## UC‑10 — Accès portail locataire/propriétaire
- **Acteur** : Locataire/Propriétaire (externe). **Pré** : `AccesExterne` créé (`baux/<pk>/acces/`).
- **Nominal** : ouverture `portail/<jeton>` → vérif. empreinte/expiration/révocation → accès borné (`DroitAcces` baux, `DroitPiece` documents) → consultation quittances/documents (`portail/<jeton>/documents/<pk>`).
- **Exceptions** : jeton expiré/révoqué → refus ; document hors périmètre → 403.
- **Post** : accès sans mot de passe, traçable. **Alternatif** : révocation (`acces/<pk>/revoquer`).

## UC‑11 — Changer de formule d'abonnement
- **Acteur** : Gérant. **Pré** : abonnement actif.
- **Nominal** : `abonnement/changer` → calcul `ChangementFormule`(sens montée/descente, frais, dépassements, fonctionnalités activées/désactivées) → application immédiate ou différée (`plan_suivant`, `plan_suivant_le`).
- **Exceptions** : descente sous un quota déjà dépassé → dépassements consignés / blocage selon politique.
- **Post** : changement immuable tracé. **Alternatifs** : résilier (préavis), renouveler.

## UC‑12 — Exécuter une tâche selon le niveau d'autonomie
- **Acteur** : système + Gérant (si risque élevé). **Pré** : `ReglageAutonomie` défini pour l'action.
- **Nominal** : un déclencheur crée `Tache`(code_action, `cle` unique/agence) → lecture du niveau → si risque élevé/suggestion : attente de validation humaine (`taches/<pk>/<decision>`) → exécution (tentatives ≤ `max_tentatives`, `execution_prevue_le`).
- **Exceptions** : clé déjà présente → pas de doublon ; échec → `derniere_erreur`, nouvelle tentative bornée ; validation non donnée avant `echeance_validation` → non exécutée.
- **Post** : tâche terminée/échouée, traçable.
