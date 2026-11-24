# 04 — Audit de la base de données

Date : 24 novembre 2026 · Mission 1 : aucun code modifié. Preuves : **[V]** vérifié par moi (commande ou exécution) · **[R]** relevé par relecture des modèles et des 22 migrations, non revérifié. Gravité : CRITICAL · HIGH · MEDIUM · LOW · INFO. Aucune requête n'a été faite sur une base de production : tout ce qui dépend des données réelles est **À VÉRIFIER**.

**Correction importante apportée à la relecture.** Elle classait le SIRET stocké dans un `PositiveSmallIntegerField` comme CRITICAL, au motif qu'aucun SIRET valide ne pourrait être enregistré. **Testé à l'exécution : une valeur à 14 chiffres est ACCEPTÉE aujourd'hui**, car SQLite et Django n'imposent aucune borne aux entiers dans cette configuration. Le défaut devient **bloquant au passage à PostgreSQL** (petit entier borné à 32 767). Il est donc classé HIGH et traité comme prérequis de la Phase 4. Le même raisonnement vaut pour les téléphones d'extranet.

## 1. Constats

| ID | Gravité | Constat | Preuve | Fichier | Impact | Recommandation | Effort | Dépendances |
|---|---|---|---|---|---|---|---|---|
| DB-01 | **HIGH** | **SIRET en `PositiveSmallIntegerField`** (validateur : 14 chiffres) ; migrations 0003 et 0004 l'ont converti depuis un champ texte | [V] type, [V] acceptation sur SQLite, [R] migrations | `accounts/models.py:40`, `accounts/migrations/0003…`, `0004…` | accepté aujourd'hui ; **refusé sur PostgreSQL** ; un zéro initial est perdu ; la conversion en place peut corrompre ou refuser des données | `CharField(14)` + validateur + `CheckConstraint` ; migration en 3 temps (colonne texte, copie avec zéros à gauche, bascule) | 3 h | D3, Phase 4 |
| DB-02 | **HIGH** | **Téléphones extranet en `PositiveIntegerField`, uniques globalement** | [V] | `md_extranet/models.py:22,27` | zéro initial et `+` perdus ; un numéro à 11 chiffres dépasse 2 147 483 647 sur PostgreSQL | `CharField(20)` + validateur, unicité par compte | 3 h | D3 |
| DB-03 | **HIGH** | **Finance en texte** : `OPERATION_DIVERSE.debit` et `credit` ; `taux_interet` et `duree_pret` du prêt (« 12jr, 02mois, 5ans ») ; taux, TVA et honoraires du mandat | [V] | `md_cptable/models.py:120,123`, `md_finance/models.py:64-67`, `md_reg/models.py:83-96` | aucun calcul d'équilibre, de TVA ni de mensualité ; « abc » passe en base | `DecimalField(14,2)` pour les montants, `(6,4)` pour les taux, durée en mois entiers | 8 h | D3 |
| DB-04 | HIGH | **Types mixtes dans le prêt** : capital et intérêt en décimal, mais `assurance` et `echeance` en entier ; `montant_os` des travaux en entier | [R] | `md_finance/models.py:96-103`, `md_travaux/models.py:335` | centimes perdus, précision incohérente | uniformiser en décimal | inclus DB-03 | — |
| DB-05 | **HIGH** | **`CASCADE` sur la comptabilité** : `OPERATION_DIVERSE` supprimée avec son compte, son journal, son propriétaire ou son module ; prêts supprimés avec leurs comptes | [V] 5 clés étrangères en `CASCADE` | `md_cptable/models.py:94-111`, `md_finance/models.py:16-57` | supprimer un journal ou un propriétaire efface des écritures sans trace | `PROTECT` + suppression logique ; contrôle préalable des orphelins | 3 h | audit d'historique (DB-13) |
| DB-06 | **HIGH** | **`DO_NOTHING` sur de nombreuses clés** (GED : 7 liens ; travaux : 13) et `CASCADE` incohérent sur `immeuble` | [R] | `md_GED/models.py:56,74-94`, `md_travaux/models.py:222-725` | orphelins sur SQLite ou MySQL ; `IntegrityError` sur PostgreSQL | `PROTECT` ou `SET_NULL` ; nettoyer les orphelins avant | 3 h | D3 |
| DB-07 | **HIGH** | **Modèles locatifs et syndic réduits à un nom** : 8 modèles `md_locative` + 2 `md_syndic`, sans `user` ni lien entre bail, bien, locataire et propriétaire | [V] | `md_locative/models.py:33-93`, `md_syndic/models.py` | le métier locatif n'est pas modélisé ; aucune isolation si on les expose | concevoir le schéma cible avec le métier **avant** de migrer | 16 à 24 h | entretiens (REQ-DEC-02) |
| DB-08 | **HIGH** | **Unicités globales** (documents, plan comptable, journaux, prêts, échéances, travaux, extranet, comptes) ; `numero_echeance` unique globalement | [V] `numero_echeance` unique | `md_finance/models.py:82-88`, `md_cptable/models.py`, `md_travaux/models.py`, `md_GED/models.py:62-67` | **le deuxième prêt échoue sur l'échéance n° 1** ; divulgation d'existence entre comptes | `UniqueConstraint(propriétaire, champ)`, `(prêt, numéro)` ; contrôle des doublons d'abord | 6 à 8 h | D3 |
| DB-09 | MEDIUM | **Propriété manquante ou nullable** : `FICHE_PROPRIETAIRE_locat.user` et `FICHE_DOCUMENT.user` nullables ; échéances, éléments d'état des lieux et presque tous les modèles `md_travaux` sans `user` | [R] | `md_locative/models.py:10-18`, `md_GED/models.py:46-53` | lignes orphelines ; unicité `(user, email)` sans effet sur les NULL | rattacher par la chaîne de clés, journaliser les restes, puis `null=False` | 6 à 10 h | D2, D3 |
| DB-10 | MEDIUM | **Aucune contrainte `CHECK`** dans tout le dépôt | [R] | tous les `models.py` | dates inversées, montants négatifs ou à la fois débit et crédit acceptés | `date_fin ≥ date_deb`, `montant > 0`, débit ou crédit exclusif ; d'abord en contrôle, puis en contrainte | 4 h | DB-03 |
| DB-11 | MEDIUM | **Booléens nullables** (`is_mandat` et trois autres, `null=True, default=False`) ; texte avec `null=True` | [R] | `md_reg/models.py:36-82` | trois états sans sens | `null=False` après conversion des NULL | 1 h | — |
| DB-12 | MEDIUM | **Index inutiles ou redondants** : `db_index` en plus de `unique` ; 11 index sur des champs texte jamais filtrés dans `FICHE_AUTRE_INFOS` ; index sur la clé privée ; `Index(['id','libelle'])` incluant la clé primaire | [R] | `md_reg/models.py:72-96`, `md_cptable/models.py:83-86`, `md_travaux/models.py:701,722` | coût d'écriture sans bénéfice | retirer après vérification des requêtes | 2 h | — |
| DB-13 | **HIGH** | **Aucun historique** : pas de `created_at` ni `updated_at` sur les modèles métier (finance, documents, mandats, sinistres) ; aucune piste d'audit ni suppression logique | [R] | tous les `models.py` | les écritures se modifient et se suppriment sans trace | mixin d'horodatage ; table d'audit en ajout seul ; suppression logique des objets à valeur légale | 12 à 16 h | architecture d'audit |
| DB-14 | MEDIUM | **Noms trompeurs ou fautifs persistés en colonnes** : `desigantion`, `sinsitre`, `iscription`, `dernier_numro`, `dure_vie_equipement` (une date pour une durée) ; **deux modèles `FICHE_AUTRE_INFOS`** | [R] | `md_travaux/models.py`, `md_locative/models.py`, `md_reg/models.py:58`, `md_travaux/models.py:517` | confusion ; risque d'erreur de maintenance | `RenameField` (réversible), un module à la fois | 6 h | — |
| DB-15 | MEDIUM | **`__str__` cassés** : référencent des attributs inexistants | [R] | `md_travaux/models.py:167,502`, `md_locative/models.py:165` | `AttributeError` dans l'administration et les listes | corriger | 0,5 h | — |
| DB-16 | MEDIUM | **Trois profils utilisateur en `OneToOne`** aux champs répétés ; rien n'empêche un même utilisateur d'avoir plusieurs profils | [R] | `accounts/models.py:35,117,197` | incohérences d'identité | un profil typé avec contrainte | 6 h | D6 |
| DB-17 | MEDIUM | **Unicité de l'e-mail posée en mémoire**, sans contrainte en base ; migration `auth` 0013 « fantôme » | [V] | `accounts/models.py:11` | doublons possibles hors formulaire | décision D6 | 3 à 8 h | D3, D6 |
| DB-18 | HIGH | **Migration `md_GED/0003` déplace des fichiers hors transaction** ; les échecs sont seulement journalisés ; retour arrière incomplet | [V] `shutil.move` et `except OSError` | `md_GED/migrations/0003_stockage_prive.py:32-34` | en cas d'échec ultérieur, des fichiers ont déjà bougé ; données séparées de leurs enregistrements | copier, vérifier un hash, supprimer ensuite dans une étape distincte | 3 h | sauvegarde préalable |
| DB-19 | MEDIUM | **Migrations de données non rejouées sur données réelles** : `md_reg/0003` pose une unicité avec `default=0` (corrigée par `0004`) ; les rattachements de `user` ne sont jamais resserrés | [R] | `md_reg/migrations/0003…`, `0004…`, `md_GED/0002`, `md_locative/0002` | si la production contenait plusieurs mandats, `0003` échouait | jouer toute migration sur une **copie** avec rapport avant production | 3 h | D3 |
| DB-20 | MEDIUM | **Aucune pagination** ; N+1 sur le comptage des documents par classeur ; pas de `select_related` sur les listes `md_travaux` et `md_finance` ; pas d'`ordering` dans la plupart des `Meta` | [V] 0 pagination, [R] reste | `md_GED/views.py:48`, `md_travaux/views.py:27`, `md_cptable/views.py` | lenteur dès quelques centaines de lignes ; ordre non déterministe | `Paginator`, `annotate(Count)`, `select_related`, `ordering` | 7 h | — |
| DB-21 | LOW | **`FICHE_INTERVENTION` impose trois clés** (dossier, sinistre, ordre de service) | [R] | `md_travaux/models.py:296-313` | intervention impossible sans les trois | rendre facultatives selon le métier | 1 h | métier |
| DB-22 | LOW | **Pas de champ IBAN ni de numéro de contrat/bail** ; le bail ne porte aucune donnée | [R] | `md_locative/models.py` | — | à modéliser avec DB-07 | inclus DB-07 | — |
| DB-23 | INFO | **Dates correctement typées** (aucune date en texte) ; codes postaux en `CharField` ; **aucun cycle de relation** bloquant | [R] | — | — | — | — | — |

## 2. Finance : écart avec une comptabilité fiable

Aucune conformité réglementaire n'est affirmée ni implémentée ici : ce qui suit décrit l'écart technique.

| Manque | Aujourd'hui | Cible minimale |
|---|---|---|
| Écriture à plusieurs lignes | une ligne isolée, un seul compte | en-tête (journal, date, libellé, période, statut, numéro) et lignes |
| Montants numériques | texte | décimal signé, ou débit et crédit décimaux avec `CheckConstraint` |
| Équilibre | aucun | somme des débits égale somme des crédits, vérifiée à la validation, en transaction |
| Période et exercice | aucune | exercice ouvert ou clos ; refus hors période |
| Numérotation continue | aucune | par journal et par exercice, sans trou |
| Pièces justificatives | chaîne de référence | lien vers le document de la GED |
| Immuabilité | suppression en cascade | validée = non modifiable ; correction par contre-passation |
| Piste d'audit | aucune | cf. DB-13 |
| Lien métier | échéances et ordres de service ne génèrent aucune écriture | à définir après analyse métier |

Effort indicatif : 40 à 60 h pour un noyau journal, lignes, période, équilibre, pièces et audit. **À ne pas engager sans analyse métier et réglementaire** (règle de la mission).

## 3. Stratégie de correction compatible avec les données existantes

Principe : **une seule famille de changement par déploiement**, toujours en séquence expansion → copie → vérification → bascule → nettoyage différé. Retour arrière possible tant que l'ancienne colonne existe.

| Étape | Contenu | Garde-fous |
|---|---|---|
| 0 | Sauvegarde complète de la base et des fichiers ; **restauration testée sur une copie** ; `showmigrations` et `makemigrations --check` ; mesure des anomalies par requêtes de comptage (doublons par compte, `user` NULL, SIRET hors format, débits non numériques, orphelins) | rien n'avance sans rapport chiffré (décision D3) |
| 1 | Correctifs sans risque : `__str__`, imports morts, index redondants | aucune donnée touchée |
| 2 | **Types** (SIRET, téléphones, débit et crédit, taux, montants entiers) : colonne `*_new` nullable → copie convertie avec rapport des lignes non convertibles et `reverse_code` → vérification (comptage, somme avant et après) → bascule du code → renommage → suppression de l'ancienne colonne **dans un déploiement ultérieur** | tests de conversion ; comparaison des sommes |
| 3 | **Propriété et isolation** : `user` ou organisation nullable → rattachement par la chaîne de clés → journal des orphelins → décision manuelle → `null=False` | périmètre d'abord, contrainte ensuite |
| 4 | **Unicités et CHECK** : requête de détection des doublons ; renommage ou fusion avec rapport ; `AddConstraint` ; retrait des `unique=True` globaux **après** | contrôle en mode audit avant la contrainte |
| 5 | `on_delete` : `PROTECT` après nettoyage des orphelins | les échecs de suppression deviennent des erreurs gérées |
| 6 | Horodatage et audit (valeur par défaut = date de migration, documentée) | — |
| 7 | **Finance** : nouveau noyau à côté de `OPERATION_DIVERSE` ; anciennes lignes migrées en écritures « à régulariser », jamais supprimées | rapport d'équilibre avant toute bascule |
| 8 | Fichiers GED : copie, hash, suppression différée | — |
| 9 | Renommages (`RenameField`, réversibles), un module à la fois | — |
| Après chaque étape | tests (isolation à étendre), `makemigrations --check`, comparaison des comptages et des sommes, **retour arrière joué sur la copie** | — |

## 4. Les dix constats les plus graves

DB-05 (CASCADE comptable) · DB-03 (finance en texte) · DB-08 (échéance unique globale, blocage du deuxième prêt) · DB-13 (aucun historique) · DB-07 (modèles locatifs vides) · DB-01 (SIRET, bloquant sous PostgreSQL) · DB-02 (téléphones) · DB-06 (`DO_NOTHING`) · DB-18 (déplacement de fichiers hors transaction) · DB-09 (propriété manquante).
