# Trame d'entretien : valider la gestion locative (Phase 6)

**Pourquoi.** Cinq modules ont été construits **sans aucun entretien client** (GO du responsable du 2026-11-24, condition « wedge confirmé par le terrain » non levée) : locataires, baux, loyers, quittances, relances. Chaque comportement ci-dessous est une **hypothèse** de l'équipe. Cet entretien sert à les confirmer, les corriger ou les écarter **avant** de bâtir quoi que ce soit d'autre (Phases 5 et 7 restent suspendues).

**Qui.** 5 à 8 personnes qui gèrent des locations pour des tiers : gérant d'agence, collaborateur de gestion locative, administrateur de biens indépendant. Au moins 2 personnes qui **n'utilisent pas** de logiciel aujourd'hui (tableur, papier). Durée : 45 minutes.

**Règles du jeu (non négociables).**
- **Données fictives uniquement** (la plateforme de démonstration, `docs/DEMO.md`). Ne jamais demander ni montrer de vraie donnée de locataire ou de propriétaire.
- **Démo montrée à l'écran par l'équipe**, sur une machine locale. **Aucun accès externe à la démo** tant que la rotation des secrets (SEC-04, `docs/ops/ROTATION_SECRETS.md`) n'est pas faite et qu'un hébergeur n'est pas choisi (D4).
- **Aucune promesse** de fonctionnalité ni de date. On dit : « nous cherchons à comprendre votre pratique ».
- Les textes de quittance et de relance **n'ont pas été validés juridiquement** : le dire d'emblée, et noter toute remarque d'ordre légal sans la trancher.
- Consentement à la prise de notes ; notes **sans nom** (rôle et taille d'agence suffisent).

## 1. Découverte (10 min, avant de montrer quoi que ce soit)

1. Combien de baux gérez-vous, pour combien de propriétaires, avec combien de personnes ?
2. Avec quels outils aujourd'hui (tableur, logiciel, papier) ? Qu'est-ce qui marche, qu'est-ce qui vous coûte du temps ?
3. Racontez la **dernière fois** qu'un loyer est arrivé en retard : que s'est-il passé, étape par étape ?
4. Quelle tâche voudriez-vous ne plus jamais faire à la main ? *(Si la réponse n'est pas dans les 5 modules, c'est le signal le plus important de l'entretien.)*

## 2. Les hypothèses à tester (30 min, avec la démo à l'écran)

Pour chaque ligne : montrer l'écran, poser la question, noter **confirmée / corrigée / écartée** et la réponse **dans ses mots**.

| N° | Ce que fait la démo (hypothèse) | Question à poser | Réponse qui l'invalide |
|---|---|---|---|
| **Locataires** | | | |
| H1 | Seul le **nom** est obligatoire ; e-mail, téléphone, adresse facultatifs | Quelles informations vous faut-il **toujours** sur un locataire ? | « Il me faut aussi … » (pièce d'identité, garant, employeur…) |
| H2 | Un locataire lié à un bail, même terminé, **ne peut pas être supprimé** | Que faites-vous d'un locataire parti depuis des années ? | « Je dois pouvoir l'effacer / l'archiver » |
| **Baux** | | | |
| H3 | Un bail = **un locataire principal** + colocataires facultatifs ; **une adresse en texte libre** (pas de fiche « bien ») | Gérez-vous des lots, des immeubles, des garages liés à un bail ? | « Un bail couvre plusieurs lots » ; « je dois suivre le bien lui-même » |
| H4 | Nature du bail : habitation, meublé, commercial, autre | Quels types de baux gérez-vous (saisonnier, mobilité, étudiant, professionnel…) ? | Un type fréquent manque |
| H5 | Date de fin facultative ; référence de bail unique dans l'agence | Comment numérotez-vous vos baux ? Un bail est-il reconduit ou renouvelé (nouveau bail ou avenant) ? | « Je renouvelle sur le même numéro » |
| **Loyers** | | | |
| H6 | **Une échéance par mois**, au jour du début du bail ; montant = loyer + charges **figé** à la création | Quel jour tombe le loyer ? Le loyer varie-t-il en cours de bail (indexation, révision) ? Y a-t-il des premiers mois au prorata ? | « Le premier mois est au prorata » ; « il change chaque année (IRL) » |
| H7 | **Règlement partiel autorisé**, trop-perçu refusé ; l'annulation d'un règlement est réservée au gérant | Recevez-vous des paiements en plusieurs fois ? Des trop-perçus ? Qui peut corriger une erreur de saisie ? | « Je dois pouvoir enregistrer un trop-perçu » ; « tout collaborateur doit pouvoir corriger » |
| H8 | Rien sur les **charges** : régularisation annuelle, dépôt de garantie, assurance | Qu'est-ce qui vous prend le plus de temps après le loyer ? | « La régularisation des charges » (manque majeur à noter) |
| **Quittances** | | | |
| H9 | Une quittance **seulement pour un mois entièrement réglé** ; détail loyer / charges ; numéro = référence du bail / n° d'échéance | Que remettez-vous quand un locataire paie en partie ? Quel format de numérotation vous faut-il ? Quelles mentions sont obligatoires chez vous ? | « Je donne un reçu partiel » ; « il me faut un numéro continu » |
| H10 | La quittance se télécharge en **PDF** | Comment la remettez-vous (e-mail, courrier, portail) ? | « Je dois l'envoyer automatiquement » |
| **Relances** | | | |
| H11 | **Deux niveaux** : rappel amiable, puis second rappel **7 jours après l'envoi** du premier | Combien de relances faites-vous, à quels délais, par quel canal (e-mail, SMS, téléphone, lettre) ? | « Je téléphone d'abord » ; « le délai est de … jours » |
| H12 | Le texte est un **brouillon à relire**, sans vocabulaire juridique ; envoi **à la main** ou PDF (e-mail désactivé) | Voulez-vous que l'outil envoie lui-même ? Qui valide le texte ? Que faites-vous après la deuxième relance ? | « L'envoi doit être automatique » ; « la suite est confiée à … » |
| **Transversal** | | | |
| H13 | Trois rôles : **gérant** (tout), **collaborateur** (crée, modifie), **lecture seule** ; seul le gérant supprime | Qui fait quoi dans votre équipe ? Qui doit voir quoi ? | « Les propriétaires doivent voir leurs propres biens » |
| H14 | Alerte d'accueil « N loyers impayés », « N loyers à encaisser d'ici 30 jours » | Que voulez-vous voir en ouvrant l'outil le matin ? | Une autre information passe avant |

## 3. Clôture (5 min)

- Parmi ce que vous avez vu, **qu'utiliseriez-vous demain** ? Qu'est-ce qui vous **bloquerait** ?
- Seriez-vous prêt à l'essayer **sur vos propres données**, dans quelles conditions (hébergement, sauvegarde, localisation des données) ?
- Que **paieriez-vous** pour cela, et par quel mode (par bail, par utilisateur, forfait) ? *(Sans engagement : on cherche un ordre de grandeur.)*
- Qui d'autre devrions-nous interroger ?

## Après les entretiens : décider

Reporter les réponses dans un tableau **une ligne par hypothèse** (confirmée / corrigée / écartée, avec le nombre de personnes sur le total). Décision proposée au responsable :

| Constat | Conséquence |
|---|---|
| Une hypothèse est **écartée par au moins la moitié** des personnes | corriger le module concerné **avant tout nouveau développement** |
| Une tâche **hors des cinq modules** revient chez au moins la moitié des personnes (régularisation des charges, indexation, état des lieux, dépôt de garantie…) | elle devient le **prochain module candidat**, à valider avec ces mêmes personnes |
| La gestion locative **n'est pas** ce qui fait venir (conformité, preuves, autre) | **ne pas poursuivre** la Phase 6 ; réexaminer la priorité produit (MOD-00, Phase 5) |
| Des remarques **juridiques** sur les quittances ou les relances | les transmettre à un juriste (REQ-DEC-05 et 20) **avant** tout usage réel |

Chaque décision reste celle du **responsable humain** ; ce document ne vaut pas GO pour la Phase 5 ni la Phase 7.
