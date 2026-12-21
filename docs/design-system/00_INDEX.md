# Intégration des icônes « Façades 2.0 » — documentation du design system

Branche `ui/docs`. Seuls les fichiers de ce dossier sont écrits ; le code est en lecture seule. Date : 2026-12-21.

| Fichier | Contenu |
|---|---|
| `01_AUDIT_ICONOGRAPHIQUE.md` | Constats, bibliothèques réellement utilisées, écrans à traiter par priorité, ce qui n'a pas pu être déterminé |
| `02_INVENTAIRE_EXISTANT.md` | Tous les emplacements d'icônes, comptages, commandes de vérification |
| `03_MATRICE_CORRESPONDANCE.md` | Module / écran / icône actuelle / nouvelle icône / variante / taille / statut, puis besoins sans icône |
| `04_ARCHITECTURE_ICONES.md` | Source unique, couches consommatrices, règles |
| `05_GUIDE_INTEGRATION.md` | Utilisation de la balise `{% xxl_icon %}` |
| `06_CATALOGUE_ICONES.md` | Catalogue des identifiants |
| `07_ICONES_COMPLEMENTAIRES.md` | Six icônes ajoutées hors Façades 2.0 |
| `08_ACCESSIBILITE.md` | Ce qui est en place, tests qui le prouvent, ce qui n'est pas vérifié, recette manuelle (clavier, VoiceOver, zoom) |
| `09_PERFORMANCE.md` | Poids mesurés, chargement par gabarit de base, cache, statiques versionnés (réserve `collectstatic`), Font Awesome présent mais non chargé par les pages |
| `10_TESTS_VISUELS.md` | Captures avant/après, contrôles mesurés, défauts corrigés et restes (images dans `screenshots/`) |
| `11_NON_REGRESSION.md` | Méthode, suite complète (3057 OK, 19 ignorés), tests ajoutés, garanties, retour arrière, plan de retrait de Font Awesome |
| `12_RAPPORT_FINAL.md` | Décision, tableau de contrôles, reste à faire |

Kit source : `catalogue.json` du kit Façades (56 identifiants du kit, variantes `clair`, `sombre`, `mono`, sprite `sprite.svg`, gabarit `xxl_icon.html`) ; le dépôt en compte 62 avec les six icônes de `07`.

Conventions : « fichier:ligne » est relatif à la racine du dépôt. Les comptages sont reproductibles par les commandes citées dans chaque document. Exclus des comptages de `01` à `03` : `XXL-LOCKIMMO_UI_Premium_V2/`, `docs/`, `tests/`, `.git/`. Mention « non vérifié » : la chose n'a pas été contrôlée, aucune promesse.
