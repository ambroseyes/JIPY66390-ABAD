# Matrice réglementaire : la structure (P5.4, structure seulement)

**Statut : la structure est construite et testée ; la matrice est VIDE.** Aucune règle légale n'est écrite ni livrée avec le code, les
migrations ou les tests. Les règles réelles viendront d'un juriste (REQ-DEC-05 et 20) et s'entreront par l'administration. Tout ce
que le moteur calcule aujourd'hui l'est sur des règles **fictives**, uniquement dans les tests. Cette structure ne vaut ni validation
juridique ni franchissement d'une porte.

## 1. Ce que le juriste (ou toi) fournit, ligne par ligne

Une ligne de la matrice = une **version** d'une règle. Elle correspond aux colonnes proposées dans
`docs/PROPOSITIONS_MODULES_ET_PHASES_SUSPENDUES.md` § 2 :

| Colonne proposée | Champ | Obligatoire pour valider ? | Rôle |
|---|---|---|---|
| Obligation | `intitule` (200 car.) | oui (toujours) | ce que la règle décrit |
| (identifiant) | `code` (identifiant court), `version` (1, 2, 3…) | oui | une règle évolue par **nouvelle version**, jamais par modification |
| Qui est concerné | `profil` (100 car.) | oui | profil d'agence ou de bien : à définir avec le juriste |
| Échéance ou déclencheur | `periodicite_mois` (1 à 1200) | **oui** | seule forme de calcul prévue : « tous les N mois à partir de la dernière réalisation » |
| Source | `source` (texte) | **oui** | texte officiel, article, adresse : jamais de mémoire |
| (date de lecture) | `date_consultation` | **oui** | quand la source a été consultée |
| Validation par le juriste | `reference_validation` (200 car.), `date_validation` | **oui** | référence du document de validation (**jamais un nom de personne**) ; la validation ne précède pas la consultation |
| Version, période de validité | `valide_du`, `valide_au` (inclus, facultatif) | `valide_du` oui | quand la règle est en vigueur |
| Statut | `statut` : brouillon, validée, retirée | - | seule une règle **validée** est utilisable |

**Hors périmètre de cette structure** : toute autre forme de règle (date fixe, déclencheur lié à un événement, conditions combinées).
Si la matrice du juriste en demande, ce sera un incrément à part, avec ses tests.

## 2. Le cycle de vie d'une règle

1. **Brouillon** : modifiable à volonté, incomplet autorisé, supprimable. Jamais utilisé par le moteur.
2. **Validée** : possible seulement si **tout** ce qui est « obligatoire » ci-dessus est renseigné (refusé par le formulaire **et** par la
   base de données). À partir de là, **plus rien ne se modifie** : on crée une nouvelle version. Elle ne se supprime pas (elle garde
   la trace de ce qui a été appliqué).
3. **Retirée** : définitive (ne revient jamais à validée), non supprimable. Le moteur ne l'utilise plus.

**Piste d'audit** : chaque création, modification d'un brouillon, validation et retrait d'une règle est inscrit dans la piste d'audit (qui,
quand, quelle règle : code, version, statut, opération) ; une suppression de brouillon l'est aussi (journal des suppressions). La piste ne
contient **jamais** le texte de la source ni la référence de validation. Un enregistrement sans changement n'inscrit rien.

Une limite à connaître : une écriture directe en base par un administrateur de la base contourne le formulaire et la piste (la contrainte de
base refuse malgré tout de vider une règle validée, mais pas de modifier un champ non contraint).

## 3. Ce que le moteur répond, et jamais plus

`md_conformite/moteur.py` : `evaluer(code, profil, point_de_depart, aujourd_hui)` renvoie **soit** une échéance calculée, **soit**
« indéterminé » avec les motifs. **Il n'existe pas d'état « conforme »**.

| Situation | Réponse |
|---|---|
| aucune règle pour ce code et ce profil | indéterminé |
| règle fictive hors des tests | indéterminé (refusée) |
| aucune version validée (brouillon, retirée) | indéterminé |
| aucune version validée en vigueur à cette date | indéterminé |
| **deux versions validées se chevauchent** | indéterminé (ambiguïté : le moteur ne choisit pas) |
| règle incomplète (contourne la base) | indéterminé (défense en profondeur) |
| point de départ inconnu | indéterminé (jamais deviné) |
| point de départ dans le futur | indéterminé |
| sinon | **prochaine échéance** = point de départ + périodicité, avec la règle utilisée (source, version, date de validation) pour la traçabilité |

Les fins de mois sont ramenées au dernier jour du mois (31 janvier + 1 mois = 28 ou 29 février). Les versions successives d'une même règle
doivent avoir des périodes qui **ne se chevauchent pas** (l'ancienne se termine la veille du début de la nouvelle) ; rien ne l'impose à la saisie, mais le moteur répond « indéterminé » tant qu'elles se chevauchent.

## 4. Le jeu fictif, et comment il est tenu à l'écart

- Une règle **fictive** est marquée `fictive` **et** son intitulé commence par `[FICTIF]` (imposé par la base).
- Le moteur la **refuse** sauf si `CONFORMITE_ACCEPTE_REGLES_FICTIVES` est vrai ; ce réglage est une **constante à `False`** dans
  `src/settings.py`, **jamais lue dans l'environnement** : aucun déploiement ne peut l'activer (un test le vérifie). Seuls les tests le
  changent, pour eux-mêmes.
- Aucune migration n'insère de donnée (test), une base neuve ne contient aucune règle (test).

## 5. Pour entrer la vraie matrice (quand le juriste l'aura validée)

1. Se connecter à l'administration (`/admin/`), section « Règles de conformité ».
2. Créer chaque règle en **brouillon** avec ses champs ; vérifier la source avec le juriste.
3. Quand le juriste a validé : renseigner la référence et la date de validation, passer en **validée**.
4. Ne jamais cocher « fictive ». Ne jamais réutiliser un brouillon fictif.

**Fait ensuite** : l'échéance se relie à une règle depuis sa page (détail dans `docs/IMPLEMENTATION_STATUS.md`) ; le moteur est donc branché,
mais la matrice reste vide et la page le dit.

**Pas encore fait (P5.5)** : le dossier de preuve en PDF et la création de l'échéance suivante après « faite ». Ils attendent une matrice réelle.
