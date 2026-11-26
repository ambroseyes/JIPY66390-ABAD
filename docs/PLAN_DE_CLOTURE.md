# Plan de clôture : comment terminer les phases restantes (PROPOSITION)

**Statut : PRÉPARATION, aucun GO donné.** Ce plan ordonne ce qu'il reste à faire pour clore les modules sans écran et les
Phases 5 et 7. Il ne démarre rien et ne déclare aucune porte franchie. Les heures sont des **estimations déduites** (capacité du
projet : 6 h par semaine, `docs/ROADMAP.md`). Les cases `À REMPLIR` sont à toi. Détail des propositions par module :
`docs/PROPOSITIONS_MODULES_ET_PHASES_SUSPENDUES.md`.

## 1. Ce que « terminer » veut dire, honnêtement

| Élément | « Terminé » signifie | Peut-on le terminer par du code seul ? |
|---|---|---|
| États des lieux, syndic, transaction | une **décision écrite** (construire, geler, retirer), puis, si construire, l'incrément livré | **Non** : la décision vient des entretiens |
| Phase 5 (MOD-00) | l'incrément minimal livré **et** une matrice réglementaire validée par un juriste **et** un pilote qui l'utilise | **Non** : matrice, juriste et pilote sont hors du code |
| Phase 7 (automatisation, IA) | livrée **chez un pilote** avec validation humaine systématique | **Non** : elle suppose la Phase 5 en production |

Conséquence : tant que les actions de la section 2 ne sont pas faites, **la seule chose utile est de les débloquer**. Il n'existe
pas de moyen de finir ces phases en travaillant plus vite sur le code.

## 2. La chaîne critique (dans l'ordre ; chaque ligne bloque les suivantes)

| # | Étape | Qui | Durée estimée | Débloque | Fait ? / date |
|---|---|---|---|---|---|
| 1 | **Rotation des secrets** (clé Django, mot de passe de messagerie, base SQLite de l'historique) : `docs/ops/ROTATION_SECRETS.md` | toi | environ 1 h | tout partage du code | À REMPLIR |
| 2 | **Tableau des droits** rempli, accords écrits demandés : `docs/ops/TABLEAU_DROITS_CODE.md` | toi (+ les auteurs) | 2 h de ton temps, puis délai des réponses | tout pilote ou client | À REMPLIR |
| 3 | **Choix de l'hébergement** (D4) | toi | environ 30 min de décision | un pilote réel | À REMPLIR |
| 4 | **Recruter 5 à 8 personnes** pour les entretiens : `docs/entretiens/GRILLE_NOTES_ET_SYNTHESE.md` § 1 | toi | 2 à 3 semaines (c'est le plus long) | les entretiens | À REMPLIR |
| 5 | **Faire les entretiens** (45 min chacun), remplir une fiche par entretien dans l'heure | toi (je peux préparer la démo locale) | 1 à 2 semaines | la décision de l'étape 6 | À REMPLIR |
| 6 | **Synthèse et décision** (tableau de synthèse H1 à H21, § 4 de la grille) | toi, avec moi pour le calcul | environ 2 h | Phases 5 et 6, modules restants | À REMPLIR |
| 7 | **Trouver un juriste** et lui confier la matrice réglementaire (REQ-DEC-05 et 20) | toi | délai et coût À REMPLIR | Phase 5 | À REMPLIR |
| 8 | **Trouver un pilote** prêt à utiliser le produit sur ses données (après les étapes 1 à 3) | toi | À REMPLIR | Phases 5 (mise en production) et 7 | À REMPLIR |

Les étapes 1, 2 et 3 sont **indépendantes** : tu peux les faire en parallèle des étapes 4 et 5. Les étapes 1 à 3 ne sont
nécessaires qu'avant de **partager** quoi que ce soit ; les entretiens se font sur ta machine, avec des données fictives, et
n'attendent donc que l'étape 4.

## 3. Après la décision : ce que je construis, dans quel ordre

Chaque incrément suit la méthode habituelle (tests d'abord, sabotages, CI, PostgreSQL, commit local, push sur ton ordre). Aucun ne
démarre sans ton GO écrit pour la phase concernée.

**Phase 5, découpage proposé** (somme : 40 à 56 h, dans la fourchette de la roadmap ; estimation déduite) :

| Incrément | Contenu | Heures | Condition supplémentaire |
|---|---|---|---|
| P5.1 | Échéances saisies à la main (modèle, liste, formulaire, par agence, rôles) | 8 à 10 | **FAIT** (2026-11-26) |
| P5.2 | Pièces jointes aux échéances via la GED privée existante | 6 à 8 | **FAIT** (2026-11-26) |
| P5.3 | Alertes d'accueil : en retard, à venir | 4 à 6 | **FAIT** (2026-11-26) |
| P5.4 | Matrice **versionnée en données** et moteur **fail-closed** (règle inconnue ou sans source : rien n'est affirmé) | 14 à 20 | **structure FAITE** (2026-11-26, matrice vide) ; le contenu et le branchement attendent la **matrice validée par un juriste** |
| P5.5 | Dossier de preuve en PDF (échéance, pièces, source de la règle, date) | 8 à 12 | P5.4 | **(EN COURS le 2026-11-26 : agent en copie isolée)**

À capacité de 6 h par semaine : environ 7 à 10 semaines. P5.1 à P5.3 ne dépendent pas de la matrice : elles peuvent commencer
dès le GO, pendant que le juriste travaille.

**États des lieux** (si la décision est de construire) : 3 à 4 incréments (modèle et saisie, photos par la GED, comparaison
entrée / sortie, PDF), **20 à 30 h** estimées, À REMPLIR après les entretiens. **Syndic** : au plus une fiche copropriété, **2 à
4 h**. **Transaction** : retrait de l'application vide, **1 à 2 h**, ou rien.

**Phase 7** : **non planifiée en heures** tant que la Phase 5 n'est pas en production chez un pilote ; elle se prépare avec lui
(ordre proposé dans le document de propositions : relances validées par un humain, notifications, IA qui suggère).

## 4. Critères de sortie (à valider par toi)

| Phase ou module | On peut dire « terminé » quand… | Validé par toi, date |
|---|---|---|
| Modules sans écran | chacun a une décision écrite (construire, geler, retirer) et, si construit, ses tests passent en CI et sur PostgreSQL | À REMPLIR |
| Phase 5 | P5.1 à P5.5 livrés ; matrice validée **par un juriste** (preuve conservée) ; un pilote l'a utilisée sur ses données ; aucune affirmation « conforme » sans source ; audit des actions | À REMPLIR |
| Phase 7 | validation humaine systématique prouvée par des tests ; aucun envoi ni décision automatique ; cadre écrit pour toute IA (fournisseur, lieu de traitement, accord sur les données) ; un pilote en production | À REMPLIR |

## 5. Ce que tu peux faire cette semaine (3 tâches, environ 1 h 30 en tout)

1. **Rotation des secrets** : ouvrir `docs/ops/ROTATION_SECRETS.md` et faire l'étape de la clé Django et du mot de passe de
   messagerie (30 min). Me dire « rotation faite » : je mettrai les documents à jour.
2. **Envoyer 3 messages de demande d'entretien** avec le texte de `docs/entretiens/GRILLE_NOTES_ET_SYNTHESE.md` § 1 à des
   personnes qui ne te connaissent pas (30 min). Le délai de réponse est ce qui retarde tout le reste : mieux vaut commencer
   tôt.
3. **Lister qui a écrit quoi** dans le tableau des droits : seulement la colonne « Auteur », sans rien demander encore (30 min).

## 6. Préparé sans GO et sans rien partager (FAIT le 2026-11-26)

Rien de ceci n'ouvre une phase suspendue. Livré :
- **Parcours de démonstration vérifié** (`docs/entretiens/PARCOURS_DEMO_30_MIN.md`, test `tests/test_demo_walkthrough.py`, 7 tests, 5 sabotages détectés) : la plateforme de démo existe déjà (`docs/DEMO.md`) ; je peux
  vérifier qu'un parcours complet de 30 minutes tourne en local avec des données fictives (locataires, baux, loyers, quittance,
  relance), pour que tu n'aies rien à préparer avant chaque entretien.
- **Suivi des entretiens** (`docs/entretiens/suivi_entretiens.csv`, vide, 34 colonnes dont H1 à H21), prêt à remplir sans noms.
- **Calculateur de synthèse** (`scripts/synthese_entretiens.py`, `tests/test_synthese_entretiens.py`, 21 tests, 10 sabotages détectés) : un script qui lit ce CSV et produit le tableau de synthèse H1 à H20 et la règle « écartée
  par au moins la moitié », pour que la décision soit mécanique et non intuitive.

Ces trois éléments ne touchent pas à l'application.

## 7. Décision demandée maintenant

| Question | Réponse |
|---|---|
| Lances-tu la chaîne critique par les étapes 1, 4 et 2 en parallèle ? | À REMPLIR |
| Veux-tu que je prépare les trois éléments de la section 6 ? | **Oui, fait** (2026-11-26) |
| Date visée pour le premier entretien | **Reportée** : « terminons déjà l'application, nous en déciderons plus tard » (2026-11-26) |
