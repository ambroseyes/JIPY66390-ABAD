# Cadre écrit pour toute IA (Phase 7) — modèle à remplir par le responsable

**Statut : modèle de décision. Aucune IA n'est branchée. Aucune donnée n'est envoyée à un fournisseur.** Ce document est une
**proposition de l'assistant**, que le responsable (et, pour les points juridiques, un juriste ou un délégué à la protection des
données) remplit, modifie et signe. Il répond à un critère de sortie du plan de clôture : « cadre écrit pour toute IA (fournisseur, lieu
de traitement, accord sur les données) ». **Tant que ce cadre n'est pas signé, aucune IA ne se branche** (§ 4).

Rien ici n'affirme une obligation légale : les cases juridiques sont **À REMPLIR par une personne compétente**.

## 1. Ce que l'IA aurait le droit de faire, et rien d'autre

Invariants déjà imposés par le dépôt et par le plan de clôture, que ce cadre ne peut pas assouplir :

| Règle | Où elle est déjà appliquée |
|---|---|
| **Une IA suggère, une personne décide.** Toute sortie est un **brouillon** ; rien ne part, rien ne se décide sans validation humaine | P7.1 : une proposition ne peut ni être marquée envoyée ni être envoyée tant qu'une personne ne l'a pas validée (contrôle sous verrou **et** contrainte en base) |
| **Aucun envoi ni décision automatique** | le module de proposition n'importe aucune fonction d'envoi (testé) |
| **Fonction coupée par défaut** | interrupteur d'environnement désactivé par défaut, comme `DJANGO_PROPOSER_RELANCES` |
| **Piste d'audit sans donnée personnelle** | action et niveau seulement ; jamais le texte, jamais un nom |
| **Le moteur de conformité ne dit jamais « conforme »** | `md_conformite/moteur.py` : seulement « échéance calculée » ou « indéterminé » |

Ce qu'une IA pourrait **suggérer** (à choisir, **À REMPLIR**) : ☐ reformuler un brouillon de relance · ☐ signaler une anomalie de saisie ·
☐ résumer un dossier pour une personne · ☐ autre : ______

Ce qu'une IA **ne fait jamais** : envoyer un message ; valider une règle de la matrice réglementaire ; affirmer qu'une obligation est remplie ;
écrire dans une fiche sans validation ; décider d'une relance, d'un loyer ou d'une échéance.

## 2. Décisions à prendre (aucune n'est prise)

| # | Question | Décision | Qui la prend | Date |
|---|---|---|---|---|
| 1 | **Fournisseur** (nom, offre, version du modèle **épinglée**) | À REMPLIR | responsable | |
| 2 | **Lieu de traitement** (pays, région ; les données quittent-elles l'Union européenne ?) | À REMPLIR | responsable + juriste | |
| 3 | **Accord sur les données** avec le fournisseur (sous-traitance, finalités, réutilisation pour l'entraînement : oui ou non) | À REMPLIR | juriste / DPO | |
| 4 | **Quelles données peuvent sortir** : liste blanche de champs (par exemple le niveau de retard, jamais un nom, une adresse, un e-mail, un montant nominatif) | À REMPLIR | responsable + DPO | |
| 5 | **Pseudonymisation** avant envoi : obligatoire, facultative, ou sans objet | À REMPLIR | DPO | |
| 6 | **Conservation** des échanges chez le fournisseur et chez nous (durée, suppression) | À REMPLIR | DPO | |
| 7 | **Information des personnes concernées** (locataires, propriétaires) | À REMPLIR | juriste / DPO | |
| 8 | **Coût** : plafond mensuel, et arrêt automatique au plafond | À REMPLIR | responsable | |
| 9 | **Évaluation avant usage** : jeu d'essai fictif, taux d'erreur acceptable, qui juge | À REMPLIR | responsable | |
| 10 | **Qui est responsable** d'un texte suggéré puis validé | À REMPLIR | responsable | |
| 11 | **Coupure d'urgence** : qui peut couper, en combien de temps | À REMPLIR | responsable | |
| 12 | **Gestion de la clé du fournisseur** : coffre, rotation, jamais dans un fichier suivi par Git | À REMPLIR | responsable | |

## 3. Garde-fous techniques proposés (non construits)

À construire **seulement après** signature du § 2, un incrément à la fois, **avec tests écrits d'abord et sabotages** :

1. **Une passerelle unique** : tout appel au fournisseur passe par un seul module ; aucun autre code n'appelle le réseau pour cela.
2. **Liste blanche de champs** (décision 4) appliquée **avant** l'appel, et testée avec des données fictives portant des marqueurs reconnaissables
   (un marqueur retrouvé dans la requête simulée est un échec).
3. **Interrupteur désactivé par défaut**, transmis par le kit de déploiement à `false`, refus net quand il est coupé.
4. **Plafond de volume et de coût** par exécution et par mois ; arrêt net au plafond.
5. **Sortie toujours en brouillon** : réutilisation du mécanisme de validation de la P7.1 ; une suggestion porte la mention « suggérée par une IA ».
6. **Journalisation sans contenu** : fournisseur, version, durée, volume ; jamais la requête ni la réponse.
7. **Panne du fournisseur sans conséquence** : délai maximal, erreur claire, aucune écriture partielle, aucune donnée perdue.
8. **Tests de non-régression** : l'IA désactivée, tout le reste se comporte exactement comme aujourd'hui.

## 4. Ce qui est interdit tant que ce cadre n'est pas signé

- brancher un fournisseur d'IA, même en essai ;
- envoyer une donnée de client ou de locataire, même masquée, à un service extérieur ;
- utiliser une clé d'API ailleurs que dans le coffre de l'hébergeur ;
- présenter à une personne un texte généré sans la mention de son origine.

## 5. Signature

| Rôle | Nom (ou « fonction ») | Date | Décisions du § 2 prises |
|---|---|---|---|
| Responsable du produit | À REMPLIR | | |
| Juriste ou délégué à la protection des données | À REMPLIR | | |

**Après signature**, dis « cadre IA signé » : je consigne la décision dans `DECISION_LOG.md` et je propose le premier incrément du § 3
(la passerelle, **désactivée**, avec ses tests), sans brancher de fournisseur tant que la clé n'est pas rangée dans le coffre (décision 12).
