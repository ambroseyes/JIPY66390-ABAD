# P2 « responsivité réelle » : mesure et corrections

Outil : `docs/ux/verification/mesure_responsive.py` (Playwright + Chrome, fenêtre de largeur exacte, 154 motifs de page du parcours gérant + pages d'accès, base de démonstration éphémère). Aucune capture écrite. Largeurs : 320, 390, 430, 768, 1024, 1280, 1920 et 640 (= 1280 à zoom 200 %).

## Défauts mesurés avant → après

| # | Défaut (page, largeur, élément) | Avant | Après | État |
|---|---|---|---|---|
| 1 | Document qui défile horizontalement, `/XXL-IMMO/accueil` à 640 px (zoom 200 %) : `.indicateur a`, 8 px | 1 page | 0 | VERIFIED |
| 2 | Fil d'Ariane tronqué : dernière miette réduite à 21 px (sur 198) à 320 px, ex. « Informations personnelles » | ~74 textes (390 px) | 0 | VERIFIED |
| 3 | Nom d'agence coupé par `text-overflow` (179 px sur 296) dans la barre latérale | 130 / largeur | 0 | VERIFIED |
| 4 | Champs sans classe `.champ` dans `.champ-groupe` (mon-compte) : 19 à 21 px de haut | 21 champs/largeur ≤ 768 | restent 3 pages `/compte/*` | partiel |
| 5 | Listes de filtres (`.liste-inline`, non définie) : liens de 20 px (maintenance, tâches) | ~19 liens | 0 | VERIFIED |
| 6 | 12 tableaux hors conteneur défilant ou sans `role="region" tabindex="0" aria-label` | 12 gabarits | 0 (test) | IMPLEMENTED + test |
| 7 | Modales `.modale`/`.dialogue` sans hauteur maximale ni défilement ; pas de plein écran mobile | non borné | borné 100dvh, plein écran ≤ 40 rem | IMPLEMENTED (test CSS, non mesuré en navigateur) |
| 8 | Effet de bord de la correction 2 : la miette « Échéances du prêt… » élargissait la page de 6 px à 320 px (2 pages) | 2 pages | 0 | VERIFIED |

Totaux après correction (mesure) : 0 page qui défile horizontalement à 320, 390, 640 (nouvelle mesure finale) ; 430/768/1024/1280/1920 : 0 à la mesure précédente, avant la dernière retouche du fil d'Ariane (limitée à < 48 rem, donc sans effet à ≥ 768 px ; 430 non remesuré). Textes tronqués sans raison : 0. Cibles < 44 px restantes à ≤ 768 px : 13 à 17 par largeur : 3 pages `/compte/*` (champs hors `.champ-groupe >`, gabarits du lot parcours/comptes, non modifiés) et 2 liens en ligne dans des blocs de texte (`/loyers/N/solde/`, `/relances/N/modifier`, exception WCAG 2.5.8 « lien en ligne »).

## Corrections
`static/css/serenity.css` : fil d'Ariane qui passe à la ligne ; nom d'agence qui passe à la ligne ; style des champs nus ; `.liste-inline` ; `overflow: hidden` sur `.indicateur a` ; modales bornées et défilantes, plein écran / feuille basse ≤ 40 rem. 12 gabarits de tableaux (GED, registre, locative, finance, état des lieux) : conteneur `tableau-defilant` avec `role="region" tabindex="0" aria-label`. Pas de style en ligne, pas de `!important`. Déjà en place et vérifié par lecture : menu tiroir (`aria-expanded`, Échap, focus rendu, fond inerte), viewport sans blocage du zoom, `<dialog>` natif (focus piégé, Échap).

## Tests
`tests/test_responsive_p2.py` (15 tests) ; gardes `test_feuilles_de_style`, `test_navigation`, `test_migration_l8`, `test_roles`, `test_migration_comptes`, `test_mobile`, `test_impression_l2` : OK. Suite complète non lancée (consigne).

## Non vérifié / limites
- Rendu mesuré en pages enregistrées chargées en `file://` : pas de serveur, JS de la coque actif mais pas de scénario ouverture du tiroir/modale mesuré en navigateur ; aucune vérification visuelle (« responsive non vérifié visuellement »).
- Pas d'empilement en cartes des tableaux : défilement horizontal contenu retenu.
- Pages `/compte/*` et gabarits d'inscription : hors périmètre (liv-parcours).
- 1920 px : seul l'absence de débordement est mesurée, pas l'esthétique de la largeur de lecture.
