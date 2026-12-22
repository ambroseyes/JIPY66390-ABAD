> **Historique (bandeau ajouté le 22/12/2026).** Document historique, ne pas utiliser pour l'état du code. Mesures au 22/12/2026 (commit `0b4d8d9`) : « les 62 modèles métier » est périmé : 102 modèles concrets dans les 19 applications locales (mesure par `apps.get_models()`). Les constats D1 à D9 ne sont pas revérifiés ici ; voir `docs/transformation/05_DATABASE_ASSESSMENT.md` (DB-14 signale déjà cet écart). Référence à jour : `docs/conception_v2/` (dossier de conception v2, décrit `4de350a`, écarts mesurés dans `docs/conception_v2/ECARTS_DEPUIS_LE_DOSSIER.md`) et `docs/transformation/01_ARCHITECTURE_AS_IS.md`.

# DATA_QUALITY — rapport de qualité du modèle de données (2026-11-26)

**Portée :** les 62 modèles métier de l'application (hors tables du cadre Django et journal d'audit). **Méthode :** inspection automatique des
modèles réels (types, clés étrangères, unicités, horodatages) puis lecture du code et des décisions déjà enregistrées. **Les données
d'une base réelle n'ont pas été lues** : la base locale `db.sqlite3` n'est pas suivie par Git et peut contenir des données personnelles ; la
vérification des valeurs existantes se fait par une commande en lecture seule, à lancer sur chaque base (voir D1).

**Rien dans ce rapport n'affirme qu'un système comptable est conforme à une réglementation.** Le § 3 liste des besoins à analyser avec un
comptable ou un juriste avant d'écrire du code.

## 1. Déjà corrigé (ne pas refaire)

| Sujet | Où | Preuve |
|---|---|---|
| Montants des prêts en décimal, bornés (B2-B) | `md_finance/0005` | `IMPLEMENTATION_STATUS.md`, B2-B |
| SIRET en texte de 14 chiffres (B2-E) | `accounts`, migration | B2-E |
| Téléphones de l'extranet en texte (B2-D) | `md_extranet` | B2-D |
| Loyers, échéances de loyer, relances : décimaux, contraintes en base, unicités `(bail, date)` et `(bail, numéro)` | `md_locative` | P6.x, P7.1 |
| Suppressions refusées au lieu de cascades silencieuses (classes comptables, documents, travaux) | B2-A, B3, B4, B5 | idem |
| Unicités par compte pour classe, type, journal, prêt, dossier de travaux, extranet, document (R1.8 partiel) | migrations | R1.8 |
| Aucun `FloatField` ; aucune date stockée en texte ; aucun booléen stocké en texte | mesure du 26/11/2026 | script d'inspection |

## 2. Constats ouverts, par priorité

| # | Gravité | Constat (preuve) | Risque pour les données existantes | Correction proposée | Décision requise |
|---|---|---|---|---|---|
| **D1 (FAIT le 2026-11-26)** | ~~ÉLEVÉE~~ | `OPERATION_DIVERSE.debit` et `.credit` sont des **`CharField` nullables** (`md_cptable/models.py`). Le formulaire contrôle (B2-C), **la base accepte n'importe quel texte** et un enregistrement avec deux montants ou aucun | des valeurs antérieures à B2-C peuvent être illisibles (texte libre, virgule) | `DecimalField(12, 2)` + contrainte « un seul des deux, strictement positif » ; migration qui **refuse de s'appliquer** s'il reste une valeur non convertible, en donnant leur nombre et leurs identifiants (jamais les valeurs) ; commande de contrôle en lecture seule à lancer avant | non : défaut sûr (refus, rien d'effacé) ; **à confirmer** si tu préfères conserver l'ancien texte dans une colonne de secours |
| **D2 (FAIT le 2026-11-26)** | ~~ÉLEVÉE~~ | Autres montants et taux en texte ou en entier : `FICHE_PRET_IMMOBILIER.taux_interet` (texte), `md_reg.FICHE_AUTRE_INFOS.taux_ht` et `.taux_tva` (texte nullable), `md_travaux.FICHE_ORDRE_SERVICE.montant_os` (**entier : pas de centimes**) | idem D1 ; `montant_os` : conversion entier → décimal sans perte | décimaux (taux : 5 chiffres, 3 décimales, entre 0 et 100) ; `montant_os` décimal | non |
| **D3 (décidé : numérique)** | MOYENNE | **Codes comptables en entier** : `FICHE_COMPTE_COMPTABLE.code`, `FICHE_JOURNAL_COMPTABLE.code` (`PositiveIntegerField`). Un code est un **identifiant**, pas une quantité : un code de journal alphabétique (« AC », « BQ1 ») est impossible, et un zéro initial est perdu | conversion entier → texte sans perte ; **le tri change** (« 1000 » avant « 200 » en texte) | `CharField` + validateur (lettres et chiffres) et tri explicite ; la conversion inverse refuse tout code non numérique **Réponse du responsable le 2026-11-26 : les codes sont numériques** → les entiers sont conservés, aucune migration ; reste à vérifier qu'aucun code n'exige un zéro initial |
| **D4** | MOYENNE | **41 unicités encore globales** (liste au § 4) : un nom ou une référence pris par une agence est refusé à une autre, et le message « existe déjà » **révèle** l'existence d'une donnée d'autrui. Cas le plus net : `FICHE_ORDRE_SERVICE.email_destinataire unique` (un destinataire ne pourrait recevoir qu'un seul ordre de service dans toute la plateforme) | une migration d'unicité peut échouer s'il existe déjà des doublons par compte : contrôle préalable | `UniqueConstraint(user, champ)` ; pour `email_destinataire`, **suppression** de l'unicité | oui pour `email_destinataire` (supprimer l'unicité ?) |
| **D5** | MOYENNE | **Cascades sur des données comptables** : supprimer un propriétaire supprime ses opérations diverses (`OPERATION_DIVERSE.proprio` `CASCADE`) ; supprimer un prêt supprime ses échéances. Décompte des clés étrangères : 42 `CASCADE`, 31 `RESTRICT`, 4 `PROTECT`, 2 `SET_NULL`. La suppression est réservée au gérant et la cascade est annoncée avant confirmation (D9, B4), mais **l'historique comptable disparaît** | une migration `PROTECT` ne touche aucune donnée ; elle **refuse ensuite** des suppressions qui réussissaient | `PROTECT` sur `OPERATION_DIVERSE.proprio` et `FICHE_ECHEANCE.pret_immo` ; archivage (suppression logique) à la place **Réponse du responsable le 2026-11-26 : archivé** → suppression logique (archivage) à concevoir : incrément D5, non commencé |
| **D6** | MOYENNE | **Traçabilité des modifications limitée** : 54 modèles sur 62 n'ont ni date de création ni date de modification. Le journal d'audit trace des **actions** (qui a fait quoi, sans donnée personnelle) mais **pas les valeurs avant et après** | colonnes additives, aucune perte ; les dates des lignes existantes sont **inconnues** (nullables) | mixin d'horodatage sur les modèles sensibles d'abord (prêts, comptabilité, baux, loyers, mandats) | non pour les dates ; **oui** pour conserver les valeurs avant/après (volume, données personnelles) |
| **D7** | MOYENNE | **Modèles redondants** : `FICHE_PROPOSITION_TRAVAUX` et `FICHE_PROPOSITION_SINISTRE` ont **les mêmes 10 champs** (100 %) ; `FICHE_NUMEROTATION_ORDRE_SERVICE` n'est **utilisé nulle part** hors l'admin (aucune vue, aucun formulaire) et n'a pas de propriétaire | fusion : migration lourde ; suppression du modèle mort : aucune ligne métier lue | supprimer le modèle mort après vérification qu'il est vide ; fusion des propositions **non proposée** sans décision (module travaux) | oui pour la fusion |
| **D8** | FAIBLE | 18 `CharField` **nullables** (`taux_ht`, `base_calcul`, `ref_piece`, `portable`…) : deux valeurs « vides » (`NULL` et texte vide) | normaliser les vides en `NULL` ou en texte vide : sans perte | lot de nettoyage, à faire avec D1/D2 pour ceux qui y figurent | non |
| **D9** | FAIBLE | `FICHE_ORDRE_SERVICE.numero_os`, `FICHE_ECHEANCE.numero_echeance`, `EcheanceLoyer.numero` sont des **entiers** : ce sont des compteurs, correct. `numero_siren` : longueur de colonne 150 alors que le SIREN a 9 chiffres (validateur par expression régulière présent) | aucun | réduire la colonne à 9 si le validateur est confirmé | non |

## 3. Finance : besoins à analyser (non implémentés, volontairement)

Ce qui existe : une **opération diverse à une seule ligne** (débit ou crédit, compte, journal facultatif, pièce par référence texte). Ce qui
n'existe pas, et dont la **nécessité dépend du métier et de la réglementation, à établir avec un comptable avant tout code** :

| Besoin | État | Pourquoi je ne l'écris pas maintenant |
|---|---|---|
| Écritures en partie double (lignes débit/crédit équilibrées sous une pièce) | absent : chaque opération est isolée, **aucun contrôle d'équilibre** | le périmètre (gestion locative ou tenue de comptabilité) n'est pas décidé ; un faux système comptable est pire que pas de système |
| Période comptable et clôture | absent | idem |
| Rapprochement bancaire | absent | idem |
| Pièces justificatives liées à l'écriture | partiel : une référence texte (`ref_piece`) ; la GED peut porter des documents sans lien structuré | lien à concevoir avec la règle de conservation |
| Corrections traçables (contre-passation plutôt que modification) | **absent** : une opération se modifie et se supprime ; seule l'action est tracée | change la logique d'écriture : décision métier |
| Règles d'arrondi | non définies (2 décimales à la saisie, 3 pour les échéances de prêt) | à fixer avec le comptable avant d'additionner des montants |
| Historique immuable | audit en ajout seul pour les actions, **pas pour les montants** | voir D6 |

## 4. Annexe : unicités encore globales (mesure du 26/11/2026)

Profils et comptes (acceptables car une fiche par compte, à examiner pour les téléphones et le fax, uniques sur toute la plateforme) :
`EntrepriseUserImmo` (user, SIRET, nom, fax, deux téléphones), `EtablissementUserImmo` (user, SIREN, nom, fax, deux téléphones),
`UserImmoNoPro` (user, deux téléphones), `core.Membre.user`, `Module`, `ConditionUser`.
**À traiter (D4) :** `FICHE_ORDRE_SERVICE.email_destinataire`, `FICHE_PHOTO.designation`, `FICHE_TYPE_TRAVAUX.designation`,
`FICHE_PROPOSITION_TRAVAUX.reference_devis`, `FICHE_PROPOSITION_SINISTRE.reference_devis`, `FICHE_DEMANDE_AVIS_SINISTRE.libelle`,
`FICHE_DEMANDE_AVIS_TRAVAUX.libelle`. Les autres entrées de la liste sont des unicités **voulues** (une relance par niveau et par échéance, un numéro
d'échéance par prêt ou par bail, une version de règle).

## 5. Ordre proposé, un incrément à la fois (tests d'abord, sabotages, migration vérifiée avant et après, retour arrière)

1. **D1 (fait, voir `IMPLEMENTATION_STATUS.md`)** : commande de contrôle en lecture seule + migration `debit`/`credit` en décimal + contrainte. Retour arrière : décimal → texte (mêmes valeurs, deux décimales).
2. **D2 (fait)** : taux, honoraires du mandat (que la première mesure avait manqués) et `montant_os`. **Reste en texte, à décider :** `FICHE_PRET_IMMOBILIER.duree_pret` (« 12jr, 02mois, 5ans » : l'unité est dans le texte), `md_reg.superficie`.
3. **D4** : unicités par compte, avec contrôle préalable des doublons.
4. **D3** : décidé (numérique, rien à migrer).
5. **D5** : archivage d'un propriétaire qui a des opérations (décision prise : archivé), à concevoir.
6. **D6**, **D7**, **D8**, **D9**.

**Ce que je ne fais pas :** lire le contenu d'une base réelle ; supprimer une colonne ou une ligne sans contrôle préalable et sans retour arrière ;
présenter ce modèle comme une comptabilité conforme.
