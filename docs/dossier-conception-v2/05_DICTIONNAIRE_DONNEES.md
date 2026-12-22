# 05 — Dictionnaire de données (généré depuis le code)

> Généré par analyse AST des `models.py` des 19 applications. Branche `livraison/v2-premium`. Statut : **CONFIRMÉ PAR LE CODE**.

Légende champ : `nom : Type [contraintes]`. Relations : `→ Cible (on_delete, related_name)`.


## Application `abonnements`


### Plan
- `code` : SlugField [max=40, UNIQUE]
- `nom` : CharField [max=100]
- `prix_mensuel` : DecimalField [8,2]
- `essai_jours` : PositiveIntegerField [def=45]
- `actif` : BooleanField [def=True]
- `famille` : CharField [max=15, choices, def='']
- `rang` : PositiveSmallIntegerField [def=0]
- `preavis_jours` : PositiveIntegerField [def=30]

### QuotaPlan
- `plan` : ForeignKey [→ Plan (CASCADE, rn=quotas)]
- `ressource` : SlugField [max=40]
- `limite` : PositiveIntegerField 
  - *Meta* : contraintes: quota_plan_unique_par_ressource

### FonctionnalitePlan
- `plan` : ForeignKey [→ Plan (CASCADE, rn=fonctionnalites)]
- `code` : SlugField [max=40]
  - *Meta* : contraintes: fonctionnalite_plan_unique

### Abonnement
- `organisation` : OneToOneField [→ Organisation (PROTECT, rn=abonnement)]
- `plan` : ForeignKey [→ Plan (PROTECT, rn=abonnements)]
- `statut` : CharField [max=10, choices, def=ESSAI]
- `debut` : DateField 
- `essai_fin` : DateField [null]
- `plan_suivant` : ForeignKey [→ Plan (PROTECT, rn=+), null]
- `plan_suivant_le` : DateField [null]
  - *Meta* : contraintes: abonnement_statut_connu

### EvenementAbonnement — hérite de ModeleImmuable
- `abonnement` : ForeignKey [→ Abonnement (PROTECT, rn=evenements)]
- `de_statut` : CharField [max=10]
- `vers_statut` : CharField [max=10]
- `motif` : CharField [max=200]
- `auteur` : ForeignKey [→ AUTH_USER_MODEL (PROTECT, rn=+), null]
- `cree_le` : DateTimeField 
  - *Meta* : ordering=['pk']

### PaiementRecu
- `fournisseur` : SlugField [max=40]
- `reference` : CharField [max=120]
- `abonnement` : ForeignKey [→ Abonnement (PROTECT, rn=paiements)]
- `montant` : DecimalField [10,2]
- `devise` : CharField [max=3]
- `recu_le` : DateTimeField 
  - *Meta* : contraintes: paiement_unique_par_fournisseur_et_reference

### ChangementFormule — hérite de ModeleImmuable
- `abonnement` : ForeignKey [→ Abonnement (PROTECT, rn=changements)]
- `cle` : CharField [max=64, UNIQUE]
- `plan_source` : ForeignKey [→ Plan (PROTECT, rn=+), null]
- `plan_cible` : ForeignKey [→ Plan (PROTECT, rn=+)]
- `sens` : CharField [max=10, choices]
- `frais` : DecimalField [10,2, def=Decimal('0.00')]
- `reglement` : CharField [max=10, choices]
- `effectif_le` : DateField 
- `transition` : BooleanField [def=False]
- `depassements` : JSONField [def=list]
- `fonctionnalites_activees` : JSONField [def=list]
- `fonctionnalites_desactivees` : JSONField [def=list]
- `auteur` : ForeignKey [→ AUTH_USER_MODEL (PROTECT, rn=+), null]
- `cree_le` : DateTimeField 
  - *Meta* : ordering=('pk',)

*7 classes modèles dans `abonnements`.*

## Application `accounts`


### EntrepriseUserImmo
- `user` : OneToOneField [→ User (CASCADE, rn=entrep)]
- `numero_siret` : CharField [max=14, UNIQUE]
- `numero_tva_entrep` : CharField [max=14]
- `nom_entreprise` : CharField [max=150, UNIQUE]
- `nom_representant` : CharField [max=150]
- `email_entrep` : CharField [max=150]
- `fax_entrep` : CharField [max=15, UNIQUE]
- `adresse` : CharField [max=150]
- `code_postal` : CharField [max=15]
- `cplt_adresse` : TextField [null]
- `numero_tel1` : CharField [max=15, UNIQUE]
- `numero_tel2` : CharField [max=15, UNIQUE]
- `actived` : BooleanField [def=False]

### EtablissementUserImmo
- `user` : OneToOneField [→ User (CASCADE, rn=etabl)]
- `numero_siren` : CharField [max=150, UNIQUE]
- `numero_tva_etabl` : CharField [max=14]
- `nom_etabl` : CharField [max=150, UNIQUE]
- `nom_representant_etabl` : CharField [max=150]
- `fax_etabl` : CharField [max=15, UNIQUE]
- `adresse` : CharField [max=150]
- `code_postal` : CharField [max=15]
- `cplt_adresse` : TextField [null]
- `numero_tel1` : CharField [max=15, UNIQUE]
- `numero_tel2` : CharField [max=15, UNIQUE]
- `actived` : BooleanField [def=False]

### UserImmoNoPro
- `user` : OneToOneField [→ User (CASCADE, rn=particulier)]
- `nom` : CharField [max=200]
- `prenom` : CharField [max=200]
- `adresse` : CharField [max=200]
- `code_postal` : CharField [max=15]
- `cplt_adresse` : TextField [null]
- `numero_tel1` : CharField [max=15, UNIQUE]
- `numero_tel2` : CharField [max=15, UNIQUE]
- `actived` : BooleanField [def=False]

### Module
- `entrep_user` : ManyToManyField [→ EntrepriseUserImmo]
- `etabl_user` : ManyToManyField [→ EtablissementUserImmo]
- `particulier_user` : ManyToManyField [→ UserImmoNoPro]
- `name_module` : CharField [max=150, UNIQUE]
- `slug` : SlugField [max=250, UNIQUE]
- `prix` : DecimalField [10,2]
- `activated` : BooleanField [def=False]
- `description` : TextField [null]
- `activated_at` : DateTimeField [def=timezone.now]
- `created` : DateTimeField 
- `updated` : DateTimeField 
  - *Meta* : ordering=('-activated_at',)

### ConditionUser
- `type_user` : CharField [max=200, UNIQUE, choices]
- `description` : TextField [UNIQUE]
- `created` : DateTimeField 
- `updated` : DateTimeField 
  - *Meta* : ordering=('-created',)

*5 classes modèles dans `accounts`.*

## Application `annonces`


*0 classes modèles dans `annonces`.*

## Application `audit`


### AuditEvent
- `horodatage` : DateTimeField 
- `action` : CharField [max=40, choices]
- `objet_type` : CharField [max=100]
- `objet_id` : CharField [max=64]
- `resultat` : CharField [max=10, choices, def=Resultat.SUCCES]
- `details` : JSONField [def=dict]
  - *Meta* : ordering=['-id']

*1 classes modèles dans `audit`.*

## Application `comptes`


### ProfilProfessionnel
- `organisation` : OneToOneField [→ Organisation (CASCADE, rn=profil_professionnel)]
- `raison_sociale` : CharField [max=200]
- `siret` : CharField [max=14]
- `activite` : CharField [max=200]
- `telephone` : CharField [max=30]
- `adresse` : CharField [max=300]

### ProprieteOrganisation
- `organisation` : OneToOneField [→ Organisation (CASCADE, rn=propriete)]
- `proprietaire` : ForeignKey [→ AUTH_USER_MODEL (PROTECT, rn=+)]
- `depuis` : DateTimeField [def=timezone.now]

### EvenementCompte — hérite de ModeleImmuable
- `scenario` : CharField [max=40]
- `organisation` : ForeignKey [→ Organisation (PROTECT, rn=evenements_compte)]
- `auteur` : ForeignKey [→ AUTH_USER_MODEL (SET_NULL, rn=+), null]
- `auteur_identifiant` : BigIntegerField [null]
- `cible` : ForeignKey [→ AUTH_USER_MODEL (SET_NULL, rn=+), null]
- `motif` : CharField [max=200]
- `avant` : JSONField [def=dict]
- `apres` : JSONField [def=dict]
- `cle` : CharField [max=120]
- `cree_le` : DateTimeField [def=timezone.now]
  - *Meta* : ordering=['-cree_le', '-pk'] ; contraintes: evenement_compte_cle_unique

*3 classes modèles dans `comptes`.*

## Application `core`


### Organisation
- `nom` : CharField [max=200]
- `type_compte` : CharField [max=20, choices, def=TypeCompte.PERSONNEL]
- `cree_le` : DateTimeField 

### RattacheAUneAgence *(abstrait)*
- `organisation` : ForeignKey [→ Organisation (PROTECT, rn=+), null]

### Membre
- `organisation` : ForeignKey [→ Organisation (CASCADE, rn=membres)]
- `user` : ForeignKey [→ AUTH_USER_MODEL (CASCADE, rn=adhesions)]
- `role` : CharField [max=20, choices, def=Role.COLLABORATEUR]
- `role_agence` : ForeignKey [→ RoleDefini (SET_NULL, rn=membres_porteurs), null]
  - *Meta* : contraintes: membre_une_adhesion_par_agence

### SessionUtilisateur
- `user` : ForeignKey [→ AUTH_USER_MODEL (CASCADE, rn=sessions_ouvertes)]
- `session_key` : CharField [max=40, UNIQUE]
- `cree_le` : DateTimeField [def=timezone.now]
  - *Meta* : ordering=['-cree_le', 'pk']

### Invitation
- `organisation` : ForeignKey [→ Organisation (CASCADE, rn=invitations)]
- `email` : EmailField 
- `role` : CharField [max=20, choices]
- `jeton_hash` : CharField [max=64, UNIQUE]
- `cree_le` : DateTimeField 
- `expire_le` : DateTimeField 
- `utilisee_le` : DateTimeField [null]
- `revoquee_le` : DateTimeField [null]
- `invite_par` : ForeignKey [→ AUTH_USER_MODEL (SET_NULL, rn=+), null]
  - *Meta* : ordering=['-id']

### Permission
- `code` : CharField [max=100, UNIQUE]
- `libelle` : CharField [max=200]
  - *Meta* : ordering=['code']

### RoleDefini
- `organisation` : ForeignKey [→ Organisation (CASCADE, rn=roles_definis), null]
- `code` : CharField [max=50]
- `nom` : CharField [max=100]
- `systeme` : BooleanField [def=False]
- `permissions` : ManyToManyField [→ Permission (rn=roles)]
  - *Meta* : ordering=['organisation_id', 'code'] ; contraintes: role_defini_code_unique_par_organisation, role_defini_code_systeme_unique, role_defini_systeme_sans_organisation

### EvenementMetier
- `id` : UUIDField [def=uuid.uuid4]
- `type` : CharField [max=100]
- `organisation` : ForeignKey [→ Organisation (PROTECT, rn=evenements)]
- `objet_type` : CharField [max=100]
- `objet_id` : CharField [max=64]
- `acteur` : ForeignKey [→ AUTH_USER_MODEL (SET_NULL, rn=+), null]
- `emis_le` : DateTimeField [def=timezone.now]
- `charge` : JSONField [def=dict]
- `correlation` : UUIDField [def=uuid.uuid4]
- `distribue_le` : DateTimeField [null]
  - *Meta* : ordering=['emis_le', 'id'] ; index: evenement_metier_a_distribuer

### LivraisonEvenement
- `evenement` : ForeignKey [→ EvenementMetier (CASCADE, rn=livraisons)]
- `abonne` : CharField [max=100]
- `livree_le` : DateTimeField [null]
- `tentatives` : PositiveSmallIntegerField [def=0]
- `derniere_erreur` : CharField [max=100]
  - *Meta* : contraintes: livraison_evenement_une_par_abonne

### ReglageAutonomie
- `organisation` : ForeignKey [→ Organisation (CASCADE, rn=reglages_autonomie)]
- `code_action` : CharField [max=100]
- `niveau` : CharField [max=20, choices]
- `modifie_le` : DateTimeField 
- `modifie_par` : ForeignKey [→ AUTH_USER_MODEL (SET_NULL, rn=+), null]
  - *Meta* : contraintes: reglage_autonomie_un_par_action, reglage_autonomie_niveau_connu

### Tache
- `id` : UUIDField [def=uuid.uuid4]
- `organisation` : ForeignKey [→ Organisation (PROTECT, rn=taches)]
- `code_action` : CharField [max=100]
- `titre` : CharField [max=200]
- `objet_type` : CharField [max=100]
- `objet_id` : CharField [max=64]
- `charge` : JSONField [def=dict]
- `cle` : CharField [max=200]
- `statut` : CharField [max=20, def='proposee']
- `niveau` : CharField [max=20, choices]
- `risque_eleve` : BooleanField [def=False]
- `priorite` : PositiveSmallIntegerField [def=3]
- `tentatives` : PositiveSmallIntegerField [def=0]
- `max_tentatives` : PositiveSmallIntegerField [def=3]
- `derniere_erreur` : CharField [max=100]
- `cree_le` : DateTimeField [def=timezone.now]
- `echeance_validation` : DateTimeField 
- `execution_prevue_le` : DateTimeField 
- `demarree_le` : DateTimeField [null]
- `terminee_le` : DateTimeField [null]
- `validee_par` : ForeignKey [→ AUTH_USER_MODEL (SET_NULL, rn=+), null]
- `validee_le` : DateTimeField [null]
- `correlation` : UUIDField [def=uuid.uuid4]
- `evenement_source` : UUIDField [null]
  - *Meta* : ordering=['priorite', 'cree_le', 'id'] ; contraintes: tache_une_par_cle_et_agence, tache_priorite_de_1_a_4, tache_statut_connu ; index: tache_a_executer

### DocumentJuridique
- `type` : CharField [max=30, choices]
- `version` : CharField [max=20]
- `langue` : CharField [max=10, def='fr']
- `titre` : CharField [max=255]
- `contenu` : TextField 
- `empreinte` : CharField [max=64]
- `statut` : CharField [max=10, choices, def=BROUILLON]
- `publie_le` : DateTimeField [null]
- `en_vigueur_le` : DateTimeField [null]
- `requiert_acceptation` : BooleanField [def=True]
- `resume_des_changements` : TextField 
- `publie_par` : ForeignKey [→ AUTH_USER_MODEL (SET_NULL, rn=+), null]
- `cree_le` : DateTimeField 
  - *Meta* : ordering=['type', 'langue', '-version'] ; contraintes: document_juridique_une_version_par_langue, document_juridique_publie_avec_dates, document_juridique_statut_connu

### AcceptationJuridique — hérite de ModeleImmuable
- `utilisateur` : ForeignKey [→ AUTH_USER_MODEL (SET_NULL, rn=acceptations_juridiques), null]
- `identifiant_utilisateur` : BigIntegerField 
- `document` : ForeignKey [→ DocumentJuridique (PROTECT, rn=acceptations)]
- `empreinte_acceptee` : CharField [max=64]
- `acceptee_le` : DateTimeField [def=timezone.now]
- `contexte` : CharField [max=20, choices]
- `identifiant_de_requete` : CharField [max=64]
- `client` : ForeignKey [→ Organisation (SET_NULL, rn=acceptations_juridiques), null]
  - *Meta* : ordering=['-acceptee_le', '-id'] ; contraintes: acceptation_une_par_utilisateur_et_version, acceptation_une_par_utilisateur_version_et_client

*13 classes modèles dans `core`.*

## Application `identites`


### IdentiteExterne
- `user` : ForeignKey [→ AUTH_USER_MODEL (CASCADE, rn=identites_externes)]
- `fournisseur` : CharField [max=32]
- `sujet` : CharField [max=255]
- `email` : EmailField 
- `email_verifie` : BooleanField [def=False]
- `cree_le` : DateTimeField [def=timezone.now]
- `derniere_utilisation` : DateTimeField [null]
  - *Meta* : contraintes: identites_fournisseur_sujet_unique, identites_un_compte_par_fournisseur

### EvenementIdentite — hérite de ModeleImmuable
- `cree_le` : DateTimeField [def=timezone.now]
- `type` : CharField [max=24, choices]
- `resultat` : CharField [max=8, choices]
- `fournisseur` : CharField [max=32]
- `utilisateur_id` : BigIntegerField [null]
- `empreinte_sujet` : CharField [max=16]
- `code` : CharField [max=64]
  - *Meta* : ordering=['-cree_le', '-pk']

### FluxAuthentification
- `empreinte_state` : CharField [max=64, UNIQUE]
- `fournisseur` : CharField [max=32]
- `intention` : CharField [max=12, choices]
- `user` : ForeignKey [→ AUTH_USER_MODEL (CASCADE, rn=+), null]
- `nonce` : CharField [max=64]
- `code_verifier` : CharField [max=128]
- `cree_le` : DateTimeField [def=timezone.now]
- `expire_le` : DateTimeField 
- `utilise_le` : DateTimeField [null]
- `code_recu` : CharField [max=2048]
- `donnees_fournisseur` : JSONField [def=dict]
- `inscription` : JSONField [null]
- `inscription_expire_le` : DateTimeField [null]
- `inscription_consommee` : BooleanField [def=False]

*3 classes modèles dans `identites`.*

## Application `md_GED`


### FICHE_CLASSEUR — hérite de RattacheAUneAgence
- `user` : ForeignKey [→ User (CASCADE)]
- `name` : CharField [max=200]
  - *Meta* : contraintes: classeur_nom_unique_par_compte

### FICHE_AUTRE_USER
- `designation` : CharField [max=200]
- `email` : EmailField 

### FICHE_DOCUMENT — hérite de RattacheAUneAgence
- `user` : ForeignKey [→ User (CASCADE, rn=documents_GD), null]
- `classeur` : ForeignKey [→ FICHE_CLASSEUR (RESTRICT, rn=documents), null]
- `name` : CharField [max=200]
- `fichier` : FileField 
- `document_interne` : BooleanField [def=False]
- `bien` : ForeignKey [→ FICHE_BIEN_LOCATIVE_locat (RESTRICT, rn=documents_bien), null]
- `copropriete` : ForeignKey [→ FICHE_COPROPRIETE (RESTRICT, rn=documents_copro), null]
- `proprietaire` : ForeignKey [→ FICHE_PROPRIETAIRE_locat (RESTRICT, rn=documents_proprio), null]
- `contact` : ForeignKey [→ FICHE_CONTACT_locat (RESTRICT, rn=documents_contact), null]
- `bail` : ForeignKey [→ FICHE_CONTRAT_BAIL_locat (RESTRICT, rn=documents_bail), null]
- `immeuble` : ForeignKey [→ FICHE_IMMEUBLE_locat (RESTRICT, rn=documents_immeub), null]
- `echeance_conformite` : ForeignKey [→ EcheanceConformite (RESTRICT, rn=pieces), null]
- `autre_user` : ForeignKey [→ FICHE_AUTRE_USER (RESTRICT, rn=documents_autre), null]
  - *Meta* : contraintes: document_nom_unique_par_compte

*3 classes modèles dans `md_GED`.*

## Application `md_conformite`


### EcheanceConformite — hérite de RattacheAUneAgence
- `user` : ForeignKey [→ User (CASCADE, rn=echeances_conformite)]
- `intitule` : CharField [max=200]
- `date_echeance` : DateField 
- `statut` : CharField [max=10, choices, def=A_FAIRE]
- `date_realisation` : DateField [null]
- `notes` : TextField 
- `regle` : ForeignKey [→ RegleConformite (RESTRICT, rn=echeances), null]
- `point_de_depart` : DateField [null]
- `precedente` : ForeignKey [→ self (SET_NULL, rn=suivantes), null]
- `cree_le` : DateTimeField 
- `modifie_le` : DateTimeField 
  - *Meta* : ordering=['date_echeance', 'pk'] ; contraintes: echeance_conformite_une_seule_suivante, echeance_conformite_regle_et_depart_ensemble, echeance_conformite_statut_et_date_coherents ; index: echeance_conformite_user_date

### RegleConformite
- `code` : SlugField [max=60]
- `version` : PositiveIntegerField 
- `profil` : CharField [max=100]
- `intitule` : CharField [max=200]
- `periodicite_mois` : PositiveSmallIntegerField [null]
- `source` : TextField 
- `date_consultation` : DateField [null]
- `reference_validation` : CharField [max=200]
- `date_validation` : DateField [null]
- `valide_du` : DateField [null]
- `valide_au` : DateField [null]
- `statut` : CharField [max=10, choices, def=BROUILLON]
- `fictive` : BooleanField [def=False]
- `cree_le` : DateTimeField 
- `modifie_le` : DateTimeField 
  - *Meta* : ordering=['code', 'profil', '-version'] ; contraintes: regle_conformite_version_unique, regle_conformite_validee_complete, regle_conformite_periode_coherente, regle_conformite_fictive_marquee

*2 classes modèles dans `md_conformite`.*

## Application `md_cptable`


### FICHE_COMPTE_COMPTABLE — hérite de RattacheAUneAgence
- `classe_comptable` : ForeignKey [→ FICHE_CLASSE_COMPTABLE (RESTRICT)]
- `user` : ForeignKey [→ User (CASCADE, rn=comptes_comptables)]
- `code` : PositiveIntegerField 
- `designation` : CharField [max=200]
  - *Meta* : contraintes: fiche_compte_comptable_code_unique_par_compte, fiche_compte_comptable_designation_unique_par_compte

### FICHE_CLASSE_COMPTABLE — hérite de RattacheAUneAgence
- `user` : ForeignKey [→ User (CASCADE)]
- `designation` : CharField [max=200]
  - *Meta* : contraintes: fiche_classe_comptable_designation_unique_par_compte

### FICHE_TYPE_COMPTABILITE — hérite de RattacheAUneAgence
- `user` : ForeignKey [→ User (CASCADE)]
- `designation` : CharField [max=200]
  - *Meta* : contraintes: fiche_type_comptabilite_designation_unique_par_compte

### FICHE_JOURNAL_COMPTABLE — hérite de RattacheAUneAgence
- `user` : ForeignKey [→ User (CASCADE)]
- `code` : PositiveIntegerField 
- `designation` : CharField [max=200]
  - *Meta* : contraintes: fiche_journal_comptable_code_unique_par_compte, fiche_journal_comptable_designation_unique_par_compte

### FICHE_PAIEMENT_CARTE_BANCAIRE — hérite de RattacheAUneAgence
- `user` : ForeignKey [→ User (CASCADE)]
- `cle_public` : CharField [max=200]
- `cle_privee` : CharField [max=200]

### OPERATION_DIVERSE — hérite de RattacheAUneAgence
- `user` : ForeignKey [→ User (CASCADE)]
- `compte_cptable` : ForeignKey [→ FICHE_COMPTE_COMPTABLE (RESTRICT)]
- `proprio` : ForeignKey [→ FICHE_PROPRIETAIRE_locat (CASCADE)]
- `module` : ForeignKey [→ Module (CASCADE), null]
- `journal` : ForeignKey [→ FICHE_JOURNAL_COMPTABLE (RESTRICT), null]
- `ref_piece` : CharField [max=200, null]
- `libelle` : CharField [max=200]
- `debit` : DecimalField [12,2, null]
- `credit` : DecimalField [12,2, null]
- `date_op` : DateField 
  - *Meta* : contraintes: operation_diverse_un_seul_montant_positif

### PeriodeComptable — hérite de RattacheAUneAgence
- `user` : ForeignKey [→ User (PROTECT, rn=periodes_comptables)]
- `debut` : DateField 
- `fin` : DateField 
- `statut` : CharField [max=10, choices, def=OUVERTE]
- `cloturee_le` : DateTimeField [null]
- `cloturee_par` : ForeignKey [→ User (PROTECT, rn=+), null]
  - *Meta* : ordering=['debut'] ; contraintes: periode_comptable_debut_avant_fin, periode_comptable_statut_connu, periode_comptable_debut_unique_par_compte

### EcritureComptable — hérite de RattacheAUneAgence, ModeleImmuable
- `user` : ForeignKey [→ User (PROTECT, rn=ecritures_comptables)]
- `journal` : ForeignKey [→ FICHE_JOURNAL_COMPTABLE (PROTECT, rn=ecritures)]
- `periode` : ForeignKey [→ PeriodeComptable (PROTECT, rn=ecritures)]
- `numero` : PositiveIntegerField 
- `date_ecriture` : DateField 
- `libelle` : CharField [max=200]
- `ref_piece` : CharField [max=200]
- `cle_idempotence` : CharField [max=100]
- `extourne_de` : OneToOneField [→ self (PROTECT, rn=extourne), null]
- `motif` : CharField [max=200]
- `saisi_par` : ForeignKey [→ User (PROTECT, rn=+)]
- `cree_le` : DateTimeField 
  - *Meta* : ordering=['date_ecriture', 'pk'] ; contraintes: ecriture_numero_unique_par_journal, ecriture_cle_unique_par_compte

### LigneEcriture — hérite de ModeleImmuable
- `ecriture` : ForeignKey [→ EcritureComptable (PROTECT, rn=lignes)]
- `compte` : ForeignKey [→ FICHE_COMPTE_COMPTABLE (PROTECT, rn=lignes_ecriture)]
- `debit` : DecimalField [12,2, def=0]
- `credit` : DecimalField [12,2, def=0]
  - *Meta* : ordering=['ecriture', 'pk'] ; contraintes: ligne_ecriture_un_seul_cote_positif

*9 classes modèles dans `md_cptable`.*

## Application `md_etat_lieu`


### FICHE_ELEMENT — hérite de RattacheAUneAgence
- `user` : ForeignKey [→ User (CASCADE)]
- `designation` : CharField [max=200]
- `description` : TextField [null]
- `observation` : TextField [null]
- `ordre` : PositiveIntegerField [def=0]

### FICHE_SOUS_ELEMENT
- `element` : ForeignKey [→ FICHE_ELEMENT (CASCADE)]
- `designation` : CharField [max=50]
- `description` : TextField [null]

### FICHE_DESCRIPTION_LOCATION — hérite de RattacheAUneAgence
- `bien` : ForeignKey [→ FICHE_BIEN_LOCATIVE_locat (CASCADE)]
- `element` : ManyToManyField [→ FICHE_ELEMENT]
- `user` : ForeignKey [→ User (CASCADE)]

### FICHE_REDACTION_ETAT_LIEUX
- `type_etat_lieux` : CharField [max=50, choices, def='entrée']
- `date` : DateField 
- `autres_infos` : TextField 
- `bail` : ForeignKey [→ FICHE_CONTRAT_BAIL_locat (CASCADE)]
- `description_location` : ForeignKey [→ FICHE_DESCRIPTION_LOCATION (CASCADE)]

### EtatDesLieux — hérite de RattacheAUneAgence
- `user` : ForeignKey [→ User (PROTECT, rn=etats_des_lieux)]
- `bail` : ForeignKey [→ FICHE_CONTRAT_BAIL_locat (PROTECT, rn=etats_des_lieux)]
- `type` : CharField [max=10, choices]
- `date_constat` : DateField 
- `etat` : CharField [max=10, choices, def=BROUILLON]
- `valide_le` : DateTimeField [null]
- `valide_par` : ForeignKey [→ User (PROTECT, rn=+), null]
- `cree_le` : DateTimeField 
  - *Meta* : ordering=['bail', 'type'] ; contraintes: etat_des_lieux_un_par_type_et_bail

### PieceEtatDesLieux
- `edl` : ForeignKey [→ EtatDesLieux (CASCADE, rn=pieces)]
- `nom` : CharField [max=80]
- `ordre` : PositiveIntegerField [def=0]
- `constat` : CharField [max=12, choices, def=A_CONSTATER]
- `observation` : TextField [def='']
  - *Meta* : ordering=['ordre', 'pk'] ; contraintes: piece_etat_des_lieux_nom_unique

### PhotoEtatDesLieux
- `piece` : ForeignKey [→ PieceEtatDesLieux (CASCADE, rn=photos)]
- `fichier` : FileField 
- `format` : CharField [max=10]
- `taille` : PositiveIntegerField 
- `empreinte` : CharField [max=64]
- `ajoutee_par` : ForeignKey [→ User (PROTECT, rn=+)]
- `cree_le` : DateTimeField 
  - *Meta* : ordering=['cree_le', 'pk'] ; contraintes: photo_etat_des_lieux_unique_par_piece

### ReserveEtatDesLieux
- `piece` : ForeignKey [→ PieceEtatDesLieux (CASCADE, rn=reserves)]
- `auteur_role` : CharField [max=12, choices]
- `texte` : TextField 
- `statut` : CharField [max=8, choices, def=OUVERTE]
- `motif_levee` : CharField [max=300, def='']
- `enregistree_par` : ForeignKey [→ User (PROTECT, rn=+)]
- `cree_le` : DateTimeField 
- `levee_le` : DateTimeField [null]
  - *Meta* : ordering=['cree_le', 'pk']

*8 classes modèles dans `md_etat_lieu`.*

## Application `md_extranet`


### FICHE_EXTRANET — hérite de RattacheAUneAgence
- `user` : ForeignKey [→ User (CASCADE)]
- `nom_enseigne` : CharField [max=200]
- `adresse` : CharField [max=200]
- `code_postal` : CharField [max=200]
- `ville` : CharField [max=200]
- `pays` : CharField [max=200]
- `tel` : CharField [max=16]
- `portable` : CharField [max=16, null]
- `email` : EmailField [max=254]
- `site_web` : URLField [max=254, null]
- `presentation` : TextField [null]
- `image_logo` : ImageField [null]
  - *Meta* : contraintes: fiche_extranet_nom_enseigne_unique_par_compte, fiche_extranet_tel_unique_par_compte, fiche_extranet_portable_unique_par_compte, fiche_extranet_email_unique_par_compte, fiche_extranet_site_web_unique_par_compte

*1 classes modèles dans `md_extranet`.*

## Application `md_finance`


### FICHE_PRET_IMMOBILIER — hérite de RattacheAUneAgence
- `cpt_comptable_capital` : ForeignKey [→ FICHE_COMPTE_COMPTABLE (RESTRICT, rn=fiches_pret_immo_cap), null]
- `cpt_comptable_interet` : ForeignKey [→ FICHE_COMPTE_COMPTABLE (RESTRICT, rn=fiches_pret_immo_inter), null]
- `cpt_comptable_frais` : ForeignKey [→ FICHE_COMPTE_COMPTABLE (RESTRICT, rn=fiches_pret_immo_frais), null]
- `cpt_comptable_assur_empr` : ForeignKey [→ FICHE_COMPTE_COMPTABLE (RESTRICT, rn=fiches_pret_immo_empr), null]
- `bien` : ForeignKey [→ FICHE_BIEN_LOCATIVE_locat (CASCADE, rn=fiches_pret_immo_bien), null]
- `immeuble` : ForeignKey [→ FICHE_IMMEUBLE_locat (CASCADE, rn=fiches_pret_immo_immeub), null]
- `copropriete` : ForeignKey [→ FICHE_COPROPRIETE (CASCADE, rn=fiches_pret_immo_copro), null]
- `user` : ForeignKey [→ User (CASCADE)]
- `proprio` : ForeignKey [→ FICHE_PROPRIETAIRE_locat (CASCADE)]
- `code` : CharField [max=200]
- `designation` : CharField [max=200]
- `montant` : DecimalField [10,2]
- `date_pret` : DateField 
- `taux_interet` : DecimalField [6,3]
- `duree_pret` : CharField [max=20]
  - *Meta* : contraintes: fiche_pret_immobilier_code_unique_par_compte, fiche_pret_immobilier_taux_entre_0_et_100, fiche_pret_immobilier_designation_unique_par_compte

### FICHE_ECHEANCE
- `pret_immo` : ForeignKey [→ FICHE_PRET_IMMOBILIER (CASCADE, rn=echeances)]
- `numero_echeance` : IntegerField 
- `date_echeance` : DateField 
- `capital` : DecimalField [10,3]
- `interet` : DecimalField [10,3]
- `assurance` : DecimalField [10,3]
- `echeance` : DecimalField [10,3]
- `capital_restant` : DecimalField [10,3]
- `is_regle` : BooleanField [def=False]
  - *Meta* : contraintes: echeance_numero_unique_par_pret

*2 classes modèles dans `md_finance`.*

## Application `md_locative`


### FICHE_PROPRIETAIRE_locat — hérite de RattacheAUneAgence
- `user` : ForeignKey [→ User (CASCADE, rn=proprietaires), null]
- `name` : CharField [max=200]
- `adress` : TextField [null]
- `email` : EmailField [max=254]
  - *Meta* : contraintes: proprietaire_email_unique_par_compte

### FICHE_LOCATAIRE_locat — hérite de RattacheAUneAgence
- `user` : ForeignKey [→ User (CASCADE, rn=locataires), null]
- `name` : CharField [max=200]
- `email` : EmailField [max=254, def='']
- `telephone` : CharField [max=30, def='']
- `adress` : TextField [null]
  - *Meta* : contraintes: locataire_email_unique_par_compte

### FICHE_LOCATION_locat — hérite de RattacheAUneAgence
- `name` : CharField [max=200]
  - *Meta* : contraintes: location_nom_unique_par_agence

### FICHE_FOURNISSEUR
- `name` : CharField [max=200]

### FICHE_CONTACT_locat
- `name` : CharField [max=200]

### FICHE_BIEN_LOCATIVE_locat — hérite de RattacheAUneAgence
- `designation` : CharField [max=200]
  - *Meta* : contraintes: bien_designation_unique_par_agence

### TYPE_BAIL — hérite de RattacheAUneAgence
- `designation` : CharField [max=50]
  - *Meta* : contraintes: type_bail_designation_unique_par_agence

### FICHE_IMMEUBLE_locat
- `designation` : CharField [max=50]

### FICHE_CONTRAT_BAIL_locat — hérite de RattacheAUneAgence
- `user` : ForeignKey [→ User (CASCADE, rn=baux), null]
- `designation` : CharField [max=200]
- `nature` : CharField [max=20, choices, def='habitation']
- `locataire` : ForeignKey [→ FICHE_LOCATAIRE_locat (PROTECT, rn=baux), null]
- `colocataires` : ManyToManyField [→ FICHE_LOCATAIRE_locat (rn=baux_en_colocation)]
- `proprietaire` : ForeignKey [→ FICHE_PROPRIETAIRE_locat (PROTECT, rn=baux), null]
- `adresse_du_bien` : CharField [max=255, def='']
- `date_debut` : DateField [null]
- `date_fin` : DateField [null]
- `loyer_mensuel` : DecimalField [10,2, def=0]
- `charges_mensuelles` : DecimalField [10,2, def=0]
- `depot_garantie` : DecimalField [10,2, def=0]
- `etat_cycle` : CharField [max=20, choices, def=ETAT_EN_VIGUEUR]
- `date_sortie` : DateField [null]
  - *Meta* : contraintes: bail_reference_unique_par_compte, bail_fin_apres_debut, bail_loyer_positif

### EcheanceLoyer — hérite de RattacheAUneAgence
- `user` : ForeignKey [→ User (CASCADE, rn=echeances_loyer), null]
- `bail` : ForeignKey [→ FICHE_CONTRAT_BAIL_locat (PROTECT, rn=echeances_loyer)]
- `numero` : PositiveIntegerField 
- `date_echeance` : DateField 
- `montant` : DecimalField [10,2]
- `loyer` : DecimalField [10,2, null]
- `charges` : DecimalField [10,2, null]
- `montant_regle` : DecimalField [10,2, def=0]
- `date_dernier_reglement` : DateField [null]
  - *Meta* : ordering=['bail', 'numero'] ; contraintes: echeance_loyer_numero_unique_par_bail, echeance_loyer_date_unique_par_bail, echeance_loyer_montant_positif, echeance_loyer_regle_positif, echeance_loyer_pas_de_trop_percu, echeance_loyer_total_egal_detail

### MouvementLoyer — hérite de RattacheAUneAgence, ModeleImmuable
- `user` : ForeignKey [→ User (PROTECT, rn=mouvements_loyer), null]
- `echeance` : ForeignKey [→ EcheanceLoyer (PROTECT, rn=mouvements)]
- `sens` : CharField [max=12, choices]
- `montant` : DecimalField [10,2]
- `date_valeur` : DateField 
- `cle_idempotence` : CharField [max=100]
- `annule` : OneToOneField [→ self (PROTECT, rn=annulation), null]
- `motif` : CharField [max=200]
- `saisi_par` : ForeignKey [→ User (PROTECT, rn=+)]
- `cree_le` : DateTimeField 
  - *Meta* : ordering=['date_valeur', 'pk'] ; contraintes: mouvement_loyer_montant_positif, mouvement_loyer_sens_connu, mouvement_loyer_seule_une_annulation_annule, mouvement_loyer_cle_unique_par_echeance

### RelanceLoyer — hérite de RattacheAUneAgence
- `user` : ForeignKey [→ User (CASCADE, rn=relances_loyer), null]
- `echeance` : ForeignKey [→ EcheanceLoyer (PROTECT, rn=relances)]
- `niveau` : PositiveSmallIntegerField 
- `objet` : CharField [max=200]
- `corps` : TextField 
- `statut` : CharField [max=10, choices, def=STATUT_BROUILLON]
- `mode_envoi` : CharField [max=10, choices, def='']
- `date_envoi` : DateField [null]
- `cree_le` : DateTimeField 
- `proposee_automatiquement` : BooleanField [def=False]
- `validee_le` : DateTimeField [null]
- `validee_par` : ForeignKey [→ User (SET_NULL, rn=+), null]
- `reste_a_la_redaction` : DecimalField [10,2, null]
- `invalidee_le` : DateTimeField [null]
- `motif_invalidation` : CharField [max=200, def='']
  - *Meta* : ordering=['echeance_id', 'niveau'] ; contraintes: relance_loyer_niveau_unique_par_echeance, relance_loyer_niveau_connu, relance_loyer_envoyee_a_une_date, relance_loyer_proposee_envoyee_validee, relance_loyer_validation_complete

### DepotBail — hérite de RattacheAUneAgence
- `user` : ForeignKey [→ User (PROTECT, rn=depots_bail)]
- `bail` : ForeignKey [→ FICHE_CONTRAT_BAIL_locat (PROTECT, rn=depots)]
- `fichier` : FileField 
- `nom_original` : CharField [max=200]
- `format` : CharField [max=10]
- `taille` : PositiveIntegerField 
- `empreinte` : CharField [max=64]
- `statut` : CharField [max=20, choices, def=DEPOSE]
- `moteur` : CharField [max=40, def='']
- `message` : CharField [max=300, def='']
- `nombre_pages` : PositiveSmallIntegerField [def=0]
- `cree_le` : DateTimeField 
  - *Meta* : ordering=['-cree_le', '-pk'] ; contraintes: depot_bail_unique_par_bail_et_empreinte

### ChampBailExtrait
- `depot` : ForeignKey [→ DepotBail (CASCADE, rn=champs)]
- `champ` : CharField [max=30]
- `valeur_proposee` : CharField [max=60, def='']
- `page` : PositiveSmallIntegerField [null]
- `extrait` : CharField [max=300, def='']
- `confiance` : CharField [max=10, choices, def=ABSENT]
- `statut` : CharField [max=10, choices, def=PROPOSE]
- `valeur_confirmee` : CharField [max=60, def='']
- `valeur_precedente` : CharField [max=60, def='']
- `confirme_par` : ForeignKey [→ User (PROTECT, rn=+), null]
- `confirme_le` : DateTimeField [null]
  - *Meta* : ordering=['pk'] ; contraintes: champ_bail_extrait_unique_par_depot, champ_bail_extrait_confirme_est_valide

### FICHE_INFOS_PROPRIETAIRE_EXTRANET — hérite de RattacheAUneAgence
- `proprietaire` : OneToOneField [→ FICHE_PROPRIETAIRE_locat (CASCADE, rn=extranet_infos)]
- `extranet` : ForeignKey [→ FICHE_EXTRANET (CASCADE, rn=users_proprio)]
- `user` : OneToOneField [→ User (CASCADE, rn=proprio_infos)]
- `iscription` : BooleanField [def=False]
- `email_envoye` : BooleanField [def=False]

### FICHE_INFOS_LOCATAIRE_EXTRANET — hérite de RattacheAUneAgence
- `locataire` : OneToOneField [→ FICHE_LOCATAIRE_locat (CASCADE, rn=extranet_infos)]
- `extranet` : ForeignKey [→ FICHE_EXTRANET (CASCADE, rn=users_locataire)]
- `user` : OneToOneField [→ User (CASCADE, rn=locataire_infos)]
- `iscription` : BooleanField [def=False]
- `email_envoye` : BooleanField [def=False]

### FICHE_INFOS_CONTACT_EXTRANET — hérite de RattacheAUneAgence
- `contact` : OneToOneField [→ FICHE_CONTACT_locat (CASCADE, rn=extranet_infos)]
- `extranet` : ForeignKey [→ FICHE_EXTRANET (CASCADE, rn=users_contact)]
- `user` : OneToOneField [→ User (CASCADE, rn=contact_infos)]
- `iscription` : BooleanField [def=False]
- `email_envoye` : BooleanField [def=False]

### HistoriqueBail — hérite de RattacheAUneAgence, ModeleImmuable
- `bail` : ForeignKey [→ FICHE_CONTRAT_BAIL_locat (PROTECT, rn=historique)]
- `transition` : CharField [max=30]
- `etat_avant` : CharField [max=20]
- `etat_apres` : CharField [max=20]
- `date_effet` : DateField 
- `motif` : CharField [max=300, def='']
- `avant` : JSONField [def=dict]
- `apres` : JSONField [def=dict]
- `montant_restitue` : DecimalField [10,2, null]
- `montant_retenu` : DecimalField [10,2, null]
- `cle_idempotence` : CharField [max=100, def='']
- `acteur` : ForeignKey [→ User (PROTECT, rn=+)]
- `cree_le` : DateTimeField 
  - *Meta* : ordering=['cree_le', 'pk'] ; contraintes: historique_bail_cle_unique_par_bail

### EntreeLocataire — hérite de RattacheAUneAgence
- `user` : ForeignKey [→ User (PROTECT, rn=entrees_locataire)]
- `cle` : CharField [max=100]
- `locataire` : ForeignKey [→ FICHE_LOCATAIRE_locat (PROTECT, rn=entrees)]
- `bail` : OneToOneField [→ FICHE_CONTRAT_BAIL_locat (PROTECT, rn=entree), null]
- `donnees` : JSONField [def=dict]
- `etat` : CharField [max=12, choices, def=EN_COURS]
- `cree_le` : DateTimeField 
  - *Meta* : ordering=['-cree_le', '-pk'] ; contraintes: entree_locataire_cle_unique_par_agence

### EtapeEntree
- `entree` : ForeignKey [→ EntreeLocataire (CASCADE, rn=etapes)]
- `etape` : CharField [max=30]
- `etat` : CharField [max=10, choices]
- `detail` : CharField [max=200, def='']
- `mis_a_jour_le` : DateTimeField 
  - *Meta* : contraintes: etape_entree_unique

### AccesExterne — hérite de RattacheAUneAgence
- `user` : ForeignKey [→ User (PROTECT, rn=acces_externes_crees)]
- `role` : CharField [max=12, choices]
- `locataire` : ForeignKey [→ FICHE_LOCATAIRE_locat (PROTECT, rn=acces_externes), null]
- `proprietaire` : ForeignKey [→ FICHE_PROPRIETAIRE_locat (PROTECT, rn=acces_externes), null]
- `email` : EmailField 
- `jeton_hash` : CharField [max=64, UNIQUE]
- `cle` : CharField [max=100, def='']
- `cree_le` : DateTimeField 
- `expire_le` : DateTimeField 
- `revoque_le` : DateTimeField [null]
- `derniere_utilisation_le` : DateTimeField [null]
  - *Meta* : ordering=['-cree_le', '-pk'] ; contraintes: acces_externe_une_seule_partie_selon_le_role, acces_externe_cle_unique_par_agence

### DroitAcces
- `acces` : ForeignKey [→ AccesExterne (CASCADE, rn=droits)]
- `bail` : ForeignKey [→ FICHE_CONTRAT_BAIL_locat (PROTECT, rn=droits_acces)]
- `periode_debut` : DateField [null]
- `periode_fin` : DateField [null]
  - *Meta* : contraintes: droit_acces_unique_par_bail

### DroitPiece
- `acces` : ForeignKey [→ AccesExterne (CASCADE, rn=pieces)]
- `document` : ForeignKey [→ FICHE_DOCUMENT (CASCADE, rn=droits_externes)]
  - *Meta* : contraintes: droit_piece_unique

*23 classes modèles dans `md_locative`.*

## Application `md_reg`


### FICHE_PROJET_MANDAT — hérite de RattacheAUneAgence
- `numero_projet_mandat` : CharField [max=200]
- `user` : ForeignKey [→ User (CASCADE)]
- `proprio_mandat` : ForeignKey [→ FICHE_PROPRIETAIRE_locat (CASCADE)]
- `adress_mandat` : TextField [null]
- `date_deb` : DateField 
- `date_fin` : DateField 
- `observations` : TextField [null]
- `is_mandat` : BooleanField [null, def=False]
  - *Meta* : contraintes: mandat_numero_unique_par_compte

### FICHE_AUTRE_INFOS
- `projet_mandat` : OneToOneField [→ FICHE_PROJET_MANDAT (CASCADE, rn=fiche_autre_infos)]
- `depot_garantie_conserv` : BooleanField [null, def=False]
- `provision_charge` : BooleanField [null, def=False]
- `type_bail` : ForeignKey [→ TYPE_BAIL (CASCADE), null]
- `mandataire_rech_loc` : BooleanField [null, def=False]
- `taux_ht` : DecimalField [?,?]
- `base_calcul` : CharField [max=50, null]
- `taux_tva` : DecimalField [?,?]
- `honoraire_ht_rech_locat` : DecimalField [?,?]
- `honoraire_ht_etat_lieu` : DecimalField [?,?]
- `superficie` : CharField [max=50, null]
- `zone` : CharField [max=50, null]
  - *Meta* : contraintes: autre_infos_taux_ht_entre_0_et_100, autre_infos_taux_tva_entre_0_et_100, autre_infos_honoraire_recherche_positif, autre_infos_honoraire_etat_lieux_positif

*2 classes modèles dans `md_reg`.*

## Application `md_syndic`


### FICHE_COPROPRIETAIRE
- `name` : CharField [max=200]

### FICHE_COPROPRIETE
- `name` : CharField [max=200]

*2 classes modèles dans `md_syndic`.*

## Application `md_transaction`


*0 classes modèles dans `md_transaction`.*

## Application `md_travaux`


### FICHE_EQUIPEMENT *(abstrait)*
- `date_installation` : DateField 
- `date_dernier_entretien` : DateField 
- `dure_vie_equipement` : DateField 
- `date_proch_entretien` : DateField 
- `type_entretien` : ForeignKey [→ FICHE_TYPE_EQUIPEMENT (CASCADE), null]

### FICHE_EQUIPEMENT_GESTION_LOCATIVE
- `periode_demd_attest` : CharField [max=200]
- `entretien_locat` : BooleanField [def=False]
- `location` : ForeignKey [→ FICHE_BIEN_LOCATIVE_locat (CASCADE, rn=location_equimt_infos), null]

### FICHE_EQUIPEMENT_COPROPRIETE
- `coproprio` : ForeignKey [→ FICHE_COPROPRIETE (CASCADE, rn=coproprio_equimt_infos), null]

### FICHE_TYPE_EQUIPEMENT
- `code` : CharField [max=50]
- `designation` : CharField [max=250]

### FICHE_NUMEROTATION_ORDRE_SERVICE
- `racine_numero` : CharField [max=4]
- `dernier_numro` : CharField [max=4]

### FICHE_PHOTO_SINISTRE
- `designation` : CharField [max=250]
- `upload` : ImageField 
- `sinistre` : ForeignKey [→ FICHE_SINISTRE (CASCADE, rn=sinistre_photo_infos)]

### FICHE_CARNET_BORD
- `date` : DateField 
- `designation` : TextField [max=250]
- `sinistre` : ForeignKey [→ FICHE_SINISTRE (CASCADE, rn=sinistre_carnet_infos)]

### FICHE_TYPE_INCIDENT
- `designation` : CharField [max=250]
- `upload` : ImageField 
- `sinistre` : ForeignKey [→ FICHE_SINISTRE (SET_NULL, rn=sinistre_incident_infos), null]

### FICHE_SINISTRE — hérite de RattacheAUneAgence
- `designation` : CharField [max=250]
- `date` : DateField 
- `statut` : CharField [max=200, choices]
- `nature_incident` : CharField [max=250, choices]
- `type_incident` : ForeignKey [→ FICHE_TYPE_INCIDENT (RESTRICT)]
- `detail` : TextField [null]
- `infos_pour_interv` : TextField [null]
- `user` : ForeignKey [→ User (CASCADE, rn=locataire_sinistre_infos)]
- `proprietaire` : ForeignKey [→ FICHE_PROPRIETAIRE_locat (RESTRICT, rn=proprio_sinistre_infos)]
- `location` : ForeignKey [→ FICHE_LOCATION_locat (RESTRICT, rn=location_sinistre_infos)]
- `bien` : ForeignKey [→ FICHE_BIEN_LOCATIVE_locat (RESTRICT, rn=bien_sinistre_infos)]

### FICHE_INTERVENTION
- `date_interv` : DateField 
- `description` : TextField 
- `observations` : TextField 
- `statut` : CharField [max=200, choices]
- `infos_pour_interv` : TextField [null]
- `lieu_interv_bien` : ForeignKey [→ FICHE_BIEN_LOCATIVE_locat (CASCADE, rn=bien_interv_infos), null]
- `lieu_interv_imm` : ForeignKey [→ FICHE_IMMEUBLE_locat (CASCADE, rn=immeuble_interv_infos), null]
- `lieu_interv_locat` : ForeignKey [→ FICHE_LOCATAIRE_locat (CASCADE, rn=locataire_interv_infos), null]
- `dossier_travaux` : ForeignKey [→ FICHE_DOSSIER_TRAVAUX (CASCADE, rn=dossier_travaux_interv_infos)]
- `sinistre` : ForeignKey [→ FICHE_SINISTRE (CASCADE, rn=sinistre_interv_infos)]
- `ordre_service` : ForeignKey [→ FICHE_ORDRE_SERVICE (CASCADE, rn=ordre_service_interv_infos)]

### FICHE_ORDRE_SERVICE — hérite de RattacheAUneAgence
- `date_creation` : DateField 
- `designation` : CharField [max=250]
- `numero_os` : IntegerField 
- `montant_os` : DecimalField [12,2]
- `date_deb_travaux` : DateField 
- `date_fin_travaux` : DateField 
- `date_validation` : DateField 
- `notes` : TextField [null]
- `email_destinataire` : CharField [max=250, UNIQUE]
- `detail_ordre_service` : TextField [null]
- `dossier_travaux` : ForeignKey [→ FICHE_DOSSIER_TRAVAUX (CASCADE, rn=dossier_travaux_orde_serv_infos)]
- `sinistre` : ForeignKey [→ FICHE_SINISTRE (CASCADE, rn=sinistre_orde_serv_infos)]
- `user` : ForeignKey [→ User (CASCADE, rn=user_orde_serv_infos)]
  - *Meta* : contraintes: ordre_service_montant_positif_ou_nul

### FICHE_DOSSIER_TRAVAUX — hérite de RattacheAUneAgence
- `reference_travaux` : CharField [max=250]
- `designation` : CharField [max=250]
- `fin_travaux` : BooleanField [def=False]
- `date_deb` : DateField 
- `date_fin` : DateField 
- `statut` : CharField [max=200, choices]
- `type_travaux` : ForeignKey [→ FICHE_TYPE_TRAVAUX (RESTRICT, rn=type_travo_dossier_travaux_infos)]
- `user` : ForeignKey [→ User (CASCADE, rn=user_dossier_travaux_infos)]
- `proprietaire` : ForeignKey [→ FICHE_PROPRIETAIRE_locat (RESTRICT, rn=proprio_dossier_travaux_infos), null]
- `location` : ForeignKey [→ FICHE_LOCATION_locat (RESTRICT, rn=proprio_dossier_travaux_infos), null]
- `bien` : ForeignKey [→ FICHE_BIEN_LOCATIVE_locat (RESTRICT, rn=proprio_dossier_travaux_infos), null]
- `description_travaux` : CharField [max=250, null]
- `infos_en_indisp_cplt` : CharField [max=250, null]
  - *Meta* : contraintes: fiche_dossier_travaux_reference_travaux_unique_par_compte, fiche_dossier_travaux_designation_unique_par_compte

### FICHE_PHOTO
- `designation` : CharField [max=250, UNIQUE]
- `upload` : ImageField 
- `dossier_travaux` : ForeignKey [→ FICHE_DOSSIER_TRAVAUX (CASCADE, rn=dossier_travaux_photos)]

### FICHE_TYPE_TRAVAUX — hérite de RattacheAUneAgence
- `designation` : CharField [max=250]
  - *Meta* : contraintes: type_travaux_designation_unique_par_agence

### FICHE_AUTRE_INFOS
- `artisan` : ForeignKey [→ FICHE_FOURNISSEUR (RESTRICT)]
- `sinistre` : ForeignKey [→ FICHE_SINISTRE (RESTRICT)]
- `montant_ht` : DecimalField [10,2]
- `tva` : DecimalField [10,2]
- `montant_ttc` : DecimalField [10,2, null]
- `acomptes` : DecimalField [10,2, null]
- `reste_payer` : DecimalField [10,2, null]
- `dossier_travaux` : ForeignKey [→ FICHE_DOSSIER_TRAVAUX (CASCADE, rn=dossier_travaux_infos)]

### COMMONFIELD_PROPOSITION *(abstrait)*
- `date` : DateField 
- `reference_devis` : CharField [max=250, UNIQUE]
- `montant_ht` : DecimalField [max=250, 10,2]
- `tva` : DecimalField [max=250, 10,2]
- `montant_ttc` : DecimalField [max=250, 10,2]
- `fin_validite` : DateField 
- `detail` : TextField [null]
- `appreciation_glob_prop` : BooleanField [def=False]
- `point_negatif` : CharField [max=250, null]
- `point_positif` : CharField [max=250, null]

### FICHE_PROPOSITION_TRAVAUX
- `dossier_travaux` : ForeignKey [→ FICHE_DOSSIER_TRAVAUX (CASCADE, rn=dossier_travaux_demande_avis)]
- `fournisseur` : ForeignKey [→ FICHE_FOURNISSEUR (RESTRICT, rn=fournisseur_proposition_travo)]

### FICHE_PROPOSITION_SINISTRE
- `sinistre` : ForeignKey [→ FICHE_SINISTRE (CASCADE, rn=sinistre_propositions)]
- `fournisseur` : ForeignKey [→ FICHE_FOURNISSEUR (RESTRICT, rn=fournisseur_propositions_sinistre)]

### COMMONFIELD_DEMANDE_DEVIS *(abstrait)*
- `date` : DateField 
- `libelle` : CharField [max=250, UNIQUE]
- `detail` : TextField [null]

### FICHE_DEMANDE_AVIS_SINISTRE
- `sinistre` : ForeignKey [→ FICHE_SINISTRE (CASCADE, rn=sinistre_demandes_avis)]
- `fournisseur` : ForeignKey [→ FICHE_FOURNISSEUR (RESTRICT, rn=fournisseur_demandes_avis_sinistre)]
  - *Meta* : index: définis

### FICHE_DEMANDE_AVIS_TRAVAUX
- `dossier_travaux` : ForeignKey [→ FICHE_DOSSIER_TRAVAUX (CASCADE, rn=dossier_travaux_demandes_avis)]
- `fournisseur` : ForeignKey [→ FICHE_FOURNISSEUR (RESTRICT, rn=fournisseur_demandes_avis_travo)]
  - *Meta* : index: définis

*21 classes modèles dans `md_travaux`.*

## Application `profils`


### ProfilUtilisateur
- `user` : OneToOneField [→ AUTH_USER_MODEL (CASCADE, rn=profil)]
- `telephone` : CharField [max=20]
- `adresse` : CharField [max=200]
- `complement_adresse` : CharField [max=200]
- `code_postal` : CharField [max=12]
- `ville` : CharField [max=100]
- `pays` : CharField [max=2]
- `type_utilisateur` : CharField [max=20, choices]
- `type_activite` : CharField [max=30, choices]
- `raison_sociale` : CharField [max=200]
- `identifiant_entreprise` : CharField [max=30]
- `numero_tva` : CharField [max=30]
- `fonction` : CharField [max=100]
- `alertes_sms` : BooleanField [def=False]
- `langue` : CharField [max=2, choices, def=Langue.FRANCAIS]
- `statut` : CharField [max=20, choices, def='']
- `cree_le` : DateTimeField 
- `modifie_le` : DateTimeField 

*1 classes modèles dans `profils`.*