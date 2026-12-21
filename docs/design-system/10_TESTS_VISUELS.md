# Tests visuels

Date : 2026-12-21. Outil : Playwright 1.66.1 avec le Chromium complet (le « headless shell » n'est pas installé : lancement par `executable_path`). Serveurs de test `runserver --noreload` sur une base SQLite jetable, avec les mêmes données avant et après. Aucun test de ce dossier n'est automatisé dans la suite : ce sont des captures et des mesures prises à la main.

## Ce qui a été fait
- 90 captures complètes : 45 « avant » (commit `2dde0c0`) et 45 « après » (état actuel), connexion et tableau de bord aux 8 résolutions (320×568, 375×812, 430×932, 768×1024, 1366×768, 1920×1080, 2560×1440, 3840×2160), huit autres écrans à 375, 768 et 1366, thème sombre à 375 et 1366.
- Le jeu complet pèse 10,3 Mo et n'est pas versionné. Seuls 19 fichiers (2,7 Mo) sont dans `docs/design-system/screenshots/` : `before/`, `after/`, `mobile/`, `desktop/`, `dark-mode/`.
- Contrôles automatiques à 320 px sur la connexion et le tableau de bord : débordement horizontal, images cassées, requêtes en erreur, erreurs de console.
- Navigation clavier : 15 tabulations sur la connexion et le tableau de bord, élément focalisé et contour de focus.

## Résultats mesurés
| Contrôle | Résultat |
|---|---|
| Images cassées, requêtes 4xx/5xx, erreurs de console | 0 sur les deux pages, avant et après |
| Premier Tab | atteint le lien d'évitement « Aller au contenu », avant et après |
| Contour de focus | visible sur les 15 éléments, 2 à 3 px ; la couleur passe du vert clair au bleu pétrole ou au vert action |
| Débordement horizontal à 320 px, connexion | aucun |
| Débordement horizontal à 320 px, tableau de bord | 351 px pour 320 avant ET après la première livraison ; **corrigé** : 320 pour 320 après correction |
| SVG sans dimensions | 15 avant, 0 après (tous ont `width` et `height`) |

## Défauts trouvés sur les captures, puis corrigés
1. Bouton « Système » du sélecteur de thème rogné dans la barre latérale à 1366 px : corrigé, lisible en entier (mesure : largeur de contenu égale à la largeur visible, en clair, en sombre et à 320 px).
2. Montants des cartes (« 1560,00 € ») coupés avec le « € » seul sur la ligne suivante, et libellés cassés mot par mot : icône placée au-dessus du chiffre, espace insécable avant « € ». Montants sur une ligne mesurés (31 px de haut contre 62).
3. Tableau « Encaissements » plus large que l'écran à 320 px : placé dans un cadre défilant. Ses barres sont coupées au bord droit tant que le cadre n'est pas défilé.

## Constaté sans correction
- La barre latérale paraît s'arrêter à 768 px sur les captures pleine page. C'est un artefact de la capture : défilée pour de vrai, elle reste collée à la fenêtre (top 0, bottom 768).
- La page de connexion annonce « Essai gratuit pendant 30 jours », alors que la constante par défaut de l'abonnement est de 45 jours (`abonnements/services.py:26`, test `tests/test_essai_par_defaut.py`). Le journal de décisions consigne « garder 30 jours » le 2026-11-26, avant la décision des 45 jours. Décision métier à prendre : rien n'a été changé.

## Non vérifié
- Les 70 captures non ouvertes (biens, formulaire, états vides, Mes agences, Équipe, sombre à 375) : elles se chargent sans erreur, mais leur rendu n'a pas été jugé. Seules cinq captures initiales et cinq captures de correction ont été regardées.
- Pas de contrôle de débordement à 320 px sur les autres écrans.
- Pas de lecteur d'écran, pas de zoom à 200 %, pas de Firefox ni Safari.
- Pas de formulaire de bail ni de relance capturé ; listes de lieux et de types de bail capturées vides.
- Les contrastes des icônes colorées (variantes clair et sombre) ne sont pas calculés.
