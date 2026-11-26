# Propositions : modules sans écran et phases 5 et 7 (à compléter plus tard)

**Statut : PROPOSITION, rien n'est décidé, aucun code n'est écrit.** Ce document ne vaut **ni GO ni franchissement d'une porte** :
les modules restants, la Phase 5 (MOD-00) et la Phase 7 (automatisation et IA) restent suspendus (`docs/IMPLEMENTATION_STATUS.md`,
§ 3). Les cases `À REMPLIR` sont volontairement vides : elles dépendent de toi, des entretiens de terrain ou d'un juriste. Je n'ai
rien inventé pour les combler, et en particulier **aucune règle légale** : elles ne viennent que d'une matrice validée par un
juriste (REQ-DEC-05 et 20).

Comment l'utiliser : relire une section, écrire la décision dans « Décision », la date et ta réponse, puis me dire « applique
la section X ». Chaque incrément suivrait la méthode habituelle (tests d'abord, sabotages, CI, PostgreSQL, commit local, push
seulement sur ton ordre).

## 1. Modules restés sans écran

| Module | Ce qui existe aujourd'hui (vérifié dans le code) | Statut du plan (`FEATURE_INVENTORY.md`) |
|---|---|---|
| États des lieux `md_etat_lieu` | 4 modèles : éléments (désignation, description, observation, ordre), sous-éléments, description d'un logement (bien + éléments), rédaction d'un état des lieux (type, date, bail, autres informations) ; aucun écran | GELER (v1.5) |
| Syndic et copropriété `md_syndic` | 2 modèles d'un seul champ chacun (nom du copropriétaire, nom de la copropriété) ; la copropriété est déjà **référencée** par les documents et les prêts, sans écran pour la créer | GELER jusqu'à la décision du segment |
| Transaction `md_transaction` | aucun modèle, aucun écran (application vide) | GELER (invariant stratégique) |

### 1.1 États des lieux

**Pourquoi c'est le candidat le plus naturel** : il se rattache à ce qui existe (un bail, un bien), c'est un acte que toute
agence de gestion locative fait à l'entrée et à la sortie d'un locataire, et il vit à côté de la Phase 6.

**Proposition** (à ne lancer qu'après les entretiens, question H20 ci-dessous) :
1. **Version minimale** : un état des lieux est lié à **un bail**, avec un type (entrée / sortie), une date, une liste de pièces
   et d'éléments avec un état (valeur à choisir : *neuf / bon / usé / dégradé* ou autre : À REMPLIR), des observations, et la
   possibilité de joindre des photos par la GED privée existante.
2. **Comparaison entrée / sortie** : afficher côte à côte l'état d'entrée et de sortie d'un même élément. C'est ce qui sert
   vraiment au gérant ; sans elle, c'est un formulaire de plus.
3. **PDF** à remettre, sur le modèle des quittances (même mécanique, mêmes limites : texte non validé juridiquement).
4. **Ce qu'on ne fait pas dans la version minimale** : signature électronique, application mobile, modèles par type de bien,
   chiffrage des réparations. Chacun est une décision séparée.

| À décider | Réponse |
|---|---|
| Faut-il commencer par ce module avant tout autre ? | À REMPLIR |
| Liste des états possibles d'un élément (neuf, bon, usé…) | À REMPLIR |
| Les photos sont-elles obligatoires ? | À REMPLIR |
| Qui signe, et comment (papier scanné, mention « lu et approuvé », autre) ? | À REMPLIR |
| Dispose-t-on d'un modèle d'état des lieux d'agence à reproduire ? (le déposer dans `docs/entretiens/`, **sans données réelles**) | À REMPLIR |
| Décision (GO / report / abandon), date | À REMPLIR |

**Hypothèse ajoutée à la grille d'entretien** (`docs/entretiens/GRILLE_NOTES_ET_SYNTHESE.md`) : **H20** — « L'état des lieux se fait par pièce et par élément, avec un état et
des photos ; l'entrée et la sortie se comparent. » *Question* : « Comment faites-vous un état des lieux aujourd'hui, et qu'est-ce
qui vous prend le plus de temps ? » *Réponse qui l'invalide* : « Je le fais sur papier fourni par le locataire / par un huissier. »

### 1.2 Syndic et copropriété

**Constat** : le modèle « copropriété » existe parce que d'autres modules en ont besoin (un document ou un prêt peut être rattaché
à une copropriété). Ce n'est **pas** un module de syndic : un vrai syndic gère des assemblées générales, des appels de fonds, des
budgets, des lots et des tantièmes, ce qui est un produit entier.

**Proposition** :
1. **Ne pas construire de module de syndic** tant qu'aucun entretien ne montre que les agences visées en font.
2. **Si, et seulement si**, des documents ou des prêts doivent être rattachés à une copropriété, ajouter une **fiche copropriété
   minimale** (nom, adresse, notes) créable depuis l'application : un seul écran de liste et de formulaire, comme les locataires.
   Le nom du copropriétaire ne se justifie pas seul : à supprimer ou à reporter.
3. Garder le reste gelé.

| À décider | Réponse |
|---|---|
| Les agences visées font-elles du syndic ? (réponse issue des entretiens) | À REMPLIR |
| Faut-il au moins une fiche copropriété minimale pour les documents et les prêts ? | À REMPLIR |
| Décision (geler / fiche minimale / module complet), date | À REMPLIR |

### 1.3 Transaction

**Proposition** : **rien**. L'application est vide et le plan la gèle (invariant stratégique). Deux options à trancher, sans
urgence :
- **Garder** l'application vide (aucun coût, aucun risque) ;
- **La retirer** de la configuration pour ne pas laisser croire qu'elle existe (un petit incrément : retrait de l'application,
  vérification qu'aucune migration ni référence n'en dépend).

| À décider | Réponse |
|---|---|
| Garder l'application vide ou la retirer ? | À REMPLIR |
| Décision, date | À REMPLIR |

## 2. Phase 5 : MOD-00 « Conformité et preuve » (suspendue)

**Idée du plan** : suivre des **échéances**, des **pièces** et des **preuves**, avec des règles **datées et sourcées**, jamais
codées de mémoire. Aucun code ne doit contenir une règle légale qui ne vienne pas d'une **matrice réglementaire validée par un
juriste**.

**Conditions pour démarrer** (aucune n'est remplie aujourd'hui) :

| Condition | État | Responsable | Date prévue |
|---|---|---|---|
| Entretiens de terrain faits et synthétisés (`docs/entretiens/`) | non faits | toi | À REMPLIR |
| Matrice réglementaire écrite, **sourcée et validée par un juriste** (REQ-DEC-05 et 20) | non écrite | toi + juriste | À REMPLIR |
| Porte G3 (isolation et sécurité) déclarée franchie par toi | non déclarée | toi | À REMPLIR |
| Rotation des secrets, droits sur le code, hébergement (D4) | non faits | toi | À REMPLIR |
| Un pilote prêt à utiliser MOD-00 sur ses propres données | aucun | toi | À REMPLIR |

**Forme proposée de la matrice** (le **contenu** reste vide tant qu'un juriste ne l'a pas validé) :

| Colonne | Contenu attendu |
|---|---|
| Obligation | description courte (À REMPLIR) |
| Qui est concerné | profil d'agence ou de bien (À REMPLIR) |
| Échéance ou déclencheur | règle de calcul de la date (À REMPLIR) |
| Source | texte officiel, article, date de consultation (À REMPLIR) |
| Date de validation par le juriste | À REMPLIR |
| Version de la règle, période de validité | À REMPLIR |

**Principes proposés pour le moteur**, repris des documents d'architecture :
- **Fail-closed** : si une règle est inconnue, périmée ou sans source, l'outil **n'affirme rien** (il ne dit jamais « conforme ») ;
- chaque résultat affiche **la source et la date de la règle** appliquée ;
- l'outil **aide à suivre**, il ne **certifie** pas ; le texte à l'écran le dit ;
- les preuves (pièces) passent par la GED privée existante et l'audit ajout-seul.

**Incrément minimal proposé** (après levée des conditions) : une liste d'échéances **saisies à la main** par le gérant, avec
une pièce jointe et un statut ; l'alerte d'accueil existante reprend ce qui est en retard. **Pas de règle automatique** dans cet
incrément : le moteur de règles vient ensuite, seulement avec la matrice validée.

| À décider | Réponse |
|---|---|
| Quelles échéances comptent le plus pour les agences interrogées ? (issu des entretiens) | À REMPLIR |
| Un juriste est-il identifié ? Budget et délai ? | À REMPLIR |
| Pilote envisagé (rôle et taille d'agence, sans nom ici) | À REMPLIR |
| Décision (GO / report / abandon), date | À REMPLIR |

## 3. Phase 7 : automatisation puis IA (suspendue)

**Condition du plan** : MOD-00 **en production chez un pilote**, des **données propres**, et une **validation humaine
systématique**. Rien n'est à construire avant.

**Ordre proposé** (du moins risqué au plus risqué) :
1. **Relances et échéances planifiées** : l'outil prépare, **un humain valide avant tout envoi**. Aujourd'hui l'envoi d'e-mails est
   désactivé volontairement (voir P6.5).
2. **Notifications internes** (tableau d'accueil, résumé hebdomadaire) : lecture seule, sans effet extérieur.
3. **Assistance IA explicable** : suggestions que la personne accepte ou refuse, avec la source de chaque suggestion, via
   l'interface définie par l'ADR-0012 (réalisation différée). **Jamais** de décision ni d'envoi automatique ; jamais de donnée de
   locataire envoyée à un service externe sans accord écrit et choix de l'hébergement.

| Condition | État | Date prévue |
|---|---|---|
| MOD-00 en production chez au moins un pilote | non | À REMPLIR |
| Données de qualité mesurée (critère et seuil) | non défini | À REMPLIR |
| Règle de validation humaine écrite (qui valide quoi) | non écrite | À REMPLIR |
| Cadre pour l'IA : fournisseur, lieu de traitement, accord sur les données personnelles | non défini | À REMPLIR |
| Décision (GO / report / abandon), date | | À REMPLIR |

## 4. Ordre de décision proposé

1. Faire les **entretiens** (grille : `docs/entretiens/GRILLE_NOTES_ET_SYNTHESE.md`) : ils tranchent les sections 1.1, 1.2 et le
   début de la section 2.
2. Remplir le **tableau des droits** (`docs/ops/TABLEAU_DROITS_CODE.md`), faire la **rotation des secrets**, **choisir
   l'hébergement** : sans cela, aucun pilote n'est possible, donc ni Phase 5 ni Phase 7.
3. Seulement ensuite, décider de la Phase 5, et jamais de la Phase 7 avant un pilote en production.

Chaque décision reste celle du responsable humain ; ce document ne la prend pas.
