# Parcours de démonstration de 30 minutes (pour les entretiens)

Ce parcours se déroule sur les **données fictives** de la plateforme de démonstration, **sur votre machine**, en partageant
l'écran. Il est vérifié par un test automatique (`tests/test_demo_walkthrough.py`) : si ce test passe, chaque écran ci-dessous
s'ouvre et chaque action fonctionne. Ce qu'il ne vérifie pas : l'apparence et la fluidité, à regarder une fois avant le premier
entretien.

**Règles de la trame, rappelées** : jamais de vraie donnée ; aucun accès externe à la démo (rotation des secrets, droits et
hébergement non faits) ; aucune promesse de fonction ni de date ; les textes de quittance et de relance **n'ont pas été validés
juridiquement** : le dire d'emblée. Les questions à poser pour chaque hypothèse sont dans
`docs/entretiens/TRAME_ENTRETIEN_PHASE6.md` et `docs/entretiens/GRILLE_NOTES_ET_SYNTHESE.md`.

## Avant l'entretien (5 minutes, une seule fois)

```
python manage.py migrate
python manage.py seed_demo
```

La commande affiche **une seule fois** les mots de passe générés des comptes de démonstration : notez-les hors du dépôt. Les
dates de la démo sont relatives au jour de sa création : **recréez une base neuve** si elle a plus de quelques semaines (les
alertes vieillissent). Démarrer l'application en local (`python manage.py runserver`), se connecter avec `gerant@demo.example`.

## Le parcours (30 minutes)

| Min | Écran | Ce qu'on montre | Hypothèses à tester |
|---|---|---|---|
| 0 à 10 | *(sans écran)* | **Découverte** : trame § 1, rien n'est montré | - |
| 10 | **Accueil** | les alertes (loyers impayés, loyers à encaisser, mandats, prêts, travaux) | H14 |
| 12 | **Locataires** | la liste, une fiche avec peu d'informations (seul le nom est obligatoire) | H1, H2 |
| 14 | **Baux** | un bail en cours, un avec colocataire, un terminé, un à venir | H3, H4, H5 |
| 17 | **Loyers d'un bail** (échéancier) | une échéance par mois, les statuts (réglé, partiel, en retard, à venir) | H6, H8 |
| 19 | **Enregistrer un règlement** sur le loyer en retard | un règlement partiel, puis le solde ; essayer un montant supérieur au reste dû : refusé | H7 |
| 21 | **Quittance** du mois réglé | le PDF ; essayer sur un mois non réglé : expliqué | H9, H10 |
| 23 | **Relances** | créer le brouillon de première relance, le relire, le modifier, ouvrir le PDF ; rappeler que l'envoi est à la main | H11, H12 |
| 26 | **Rôles** | se reconnecter en `collaborateur@demo.example` : essayer de supprimer (refusé) ; puis `lecteur@demo.example` : essayer d'ajouter (refusé) | H13 |
| 27 | **Suppression d'un dossier ou d'un prêt** (en gérant) | la confirmation annonce « Sera aussi supprimé : … » ; **ne pas confirmer** | H15 |
| 28 | **Conformité** | ajouter une échéance (contrôle annuel, par exemple), la marquer faite, la rouvrir ; rappeler que l'outil **ne vérifie aucune règle** | H21 |
| 29 | *(parler)* | « Comment faites-vous un état des lieux aujourd'hui ? » : **rien n'est à montrer** | H20 |
| 30 | **Clôture** | trame § 3 : utiliserait demain, bloquerait, prix | - |

Les hypothèses H16 (téléphones internationaux), H17 (nom de document unique par agence), H18 (SIRET) et H19 (montants comptables)
se testent **à l'oral** si la personne aborde ces sujets, ou en ouvrant l'écran correspondant (extranet, documents, comptabilité).

## Si quelque chose ne marche pas devant la personne

Ne pas improviser : dire « ce point n'est pas prêt », le noter, passer à la suite. Une démonstration qui plante n'est pas un échec
de l'entretien ; une promesse faite pour se rattraper en est un (colonne `promesse_faite` du suivi).

## Après l'entretien

1. Remplir **dans l'heure** la ligne du suivi : `docs/entretiens/suivi_entretiens.csv` (une ligne par entretien, **sans nom**).
   Codes pour chaque hypothèse : `C` confirmée, `M` corrigée, `E` écartée, `-` sans avis. `consentement` : `oui` ou `non` (un
   entretien sans consentement n'est pas compté). `tache_hors_modules` : la tâche citée en dehors des cinq modules (vide sinon).
   `remarque_juridique` et `promesse_faite` : `oui` ou `non`.
2. Après le dernier entretien, lancer la synthèse :

   ```
   python scripts/synthese_entretiens.py docs/entretiens/suivi_entretiens.csv
   ```

   Elle affiche d'abord les hypothèses **écartées**, applique la règle de la trame (au moins la moitié des personnes) et refuse
   de décider en dessous de **5 entretiens**. Elle calcule ; **la décision reste la vôtre**.
3. Ne **jamais** committer le suivi rempli dans le dépôt tel quel s'il contient autre chose que des réponses codées : pas de nom,
   pas d'adresse, pas de citation identifiante. Le fichier livré est vide, et c'est voulu.
