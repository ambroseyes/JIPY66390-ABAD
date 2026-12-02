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

## 6. Propositions de l'assistant pour chaque décision du § 2 (2026-12-01) : NON DÉCIDÉES

**Ce ne sont pas des décisions.** Chaque ligne est une proposition à accepter, modifier ou rejeter par la personne compétente. Aucune ne vaut avis juridique : les points juridiques restent à valider par un juriste ou un délégué à la protection des données. Rien n'est construit, aucun fournisseur n'est nommé, aucune offre n'est comparée (je n'ai accès à aucune donnée de performance ni de prix vérifiée).

| # | Proposition | À vérifier par |
|---|---|---|
| 1 Fournisseur | **Aucun fournisseur nommé.** Choisir par évaluation (décision 9), pas par réputation. Exiger une **version de modèle épinglée**, un modèle **local** pour tout ce qui est sensible, et au moins **deux** options par capacité pour ne pas dépendre d'un seul | responsable |
| 2 Lieu de traitement | **Local ou Union européenne seulement** ; aucune donnée hors de l'Union tant qu'un juriste ne l'a pas autorisé par écrit | responsable + juriste |
| 3 Accord sur les données | Pour tout fournisseur externe : contrat de sous-traitance signé **avant** tout appel, **interdiction de réutiliser les données pour l'entraînement**, conservation nulle ou minimale chez lui. Sans objet pour un modèle local | juriste / DPO |
| 4 Données autorisées à sortir | **Liste blanche de champs, vide au départ.** Premiers candidats : niveaux et statuts (retard, gravité), types, dates relatives. **Jamais** : nom, adresse, e-mail, téléphone, IBAN, montant nominatif, texte libre non pseudonymisé | responsable + DPO |
| 5 Pseudonymisation | **Obligatoire** avant tout envoi hors du serveur ; recommandée même en local ; masquage des e-mails, téléphones, IBAN, adresses | DPO |
| 6 Conservation | **Chez nous : empreintes seulement, jamais le contenu** (déjà la règle du § 3). Durée de conservation des empreintes à fixer par le DPO. **Chez le fournisseur : aucune conservation** exigée au contrat | DPO |
| 7 Information des personnes | Mention dans la politique de confidentialité et **mention « suggéré par une IA »** sur tout texte généré (déjà imposée au § 3) ; rédaction par le juriste | juriste / DPO |
| 8 Coût | **0 € tant que le cadre n'est pas signé** (fonction coupée). Ensuite un plafond mensuel **fixé par vous**, par agence et par cas d'usage, avec **arrêt net** au plafond | responsable |
| 9 Évaluation avant usage | Jeu d'essai **fictif** versionné, critère **mesurable par cas d'usage** (par exemple : part des champs de facture exacts après relecture, jamais « ça semble bon »), jugé par le responsable plus un gestionnaire ; aucune mise en service sans seuil atteint | responsable |
| 10 Responsabilité | La **personne qui valide** un texte ou un champ en est responsable ; la validation est journalisée (qui, quand) | responsable |
| 11 Coupure d'urgence | **Trois interrupteurs** : par environnement (existe déjà), par agence, par cas d'usage ; qui peut couper et en combien de temps : **à fixer par vous** | responsable |
| 12 Clé du fournisseur | Dans le coffre de l'hébergeur, **jamais dans Git**, rotation périodique à fixer. **Préalable bloquant** : les secrets de l'historique Git ne sont **pas encore révoqués** (REQ-DEC-18) ; ils doivent l'être **avant** toute clé d'IA | responsable |

**Ordre conseillé après signature** : voir `docs/architecture/06_AI_GATEWAY.md` § 6.6 (passerelle désactivée, puis index lexical avec citations, puis un adaptateur local sur jeu d'essai fictif, puis éventuellement l'externe, puis les agents un par capacité mesurée).
