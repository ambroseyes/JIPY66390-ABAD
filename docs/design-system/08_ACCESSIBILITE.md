# 08 — Accessibilité

Date : 2026-12-21. Branche `ui/docs`. Principe de ce document : chaque affirmation renvoie à un fichier ou à un test ; ce qui n'a pas été vérifié est écrit « non vérifié ». **Aucun rendu n'a été vu dans un navigateur, aucun lecteur d'écran n'a été lancé, aucun clavier n'a été manœuvré dans un navigateur pour ce chantier.**

## 1. Ce qui est en place

### 1.1 Icônes : décoratives ou nommées
- Gabarit `templates/components/xxl_icon.html` : sans `label=`, le SVG porte `aria-hidden="true"` et `focusable="false"` ; avec `label=`, il porte `role="img"` et `aria-label="…"` (variantes `clair`/`sombre` : `alt="…"`, ou `aria-hidden="true"` si `label` est vide).
- Règle d'usage (`04_ARCHITECTURE_ICONES.md`) : icône à côté d'un texte = décorative ; icône seule = `label=` ou nom porté par le bouton.
- Tests : `tests/test_xxl_icons.py` → `ComposantIconeTests.test_mono_decoratif_ou_nomme`, `BaliseXxlIconTests.test_rend_le_sprite_mono_par_defaut_decoratif`, `BaliseXxlIconTests.test_icone_seule_a_un_nom_accessible` ; `tests/test_coque_v2.py` → `test_every_group_and_utility_has_a_decorative_icon_that_exists`, `test_every_screen_of_a_group_has_an_icon_from_the_catalogue_and_each_menu_link_keeps_its_text`.

### 1.2 Cibles de 44 px
- `static/css/serenity.css:57` : `--cible-min: 2.75rem` (44 px à corps 16 px). `static/css/design-system/icons.css` : `--xxl-icon-target: 44px`, appliqué à `.xxl-icon-container` (`min-width`/`min-height`). `static/css/design-system/ecrans.css:10,16` : `.lien-seul.action-ligne { min-height: 44px }`, et `min-width: 44px` dans le bloc ligne 16.
- Test : `tests/test_coque_v2.py` → `test_every_link_of_the_menu_and_the_top_bar_keeps_the_minimum_touch_target`, `test_the_search_field_wraps_to_the_next_line_instead_of_shrinking_below_the_touch_target`. Les cibles `action-ligne` (ecrans.css) n'ont pas de test dédié : vérifiées par lecture du CSS seulement.

### 1.3 Focus visible
- Règle générale `static/css/serenity.css:169` : `:focus-visible { outline: 3px solid var(--couleur-focus); outline-offset: 2px }` ; règles spécifiques : menu et barre haute (l. 240), cartes interactives (l. 254), champs (l. 389), résumé d'erreurs (l. 396), cases (l. 434), `.xxl-icon-container` (`icons.css:20`), `.tb-kpi` et `.tb-raccourci` (`tableau.css:10,27`).
- Contraste de l'anneau : clair 8,97:1 sur le fond, sombre 8,91:1 (`docs/charte_couleurs_contrastes.md`, section Composants) ; test `tests/test_charte_contrastes.py` → `test_le_focus_est_visible_a_3_pour_1_sur_chaque_fond_et_sur_l_entete`.
- Lien d'évitement en premier, `main` unique, navigation nommée : `tests/test_coque_v2.py` → `test_the_skip_link_comes_first_and_targets_the_main_area`, `test_the_sidebar_is_a_named_landmark_and_the_two_searches_have_different_names`, `test_the_shell_script_never_uses_scroll_into_view_so_the_first_tab_reaches_the_skip_link`, `test_the_script_handles_keyboard_focus_and_the_inert_background_of_the_mobile_panel` ; `tests/test_coque_commune.py` → `test_the_main_landmark_is_unique`. Ces tests lisent le HTML, le CSS et le JS en texte : ils ne lancent pas de navigateur.

### 1.4 `prefers-reduced-motion`
- `static/css/design-system/icons.css:21` (transitions des icônes coupées), `static/css/design-system/tableau.css:29` (pas de translation au survol des raccourcis), `static/css/serenity.css:596` (bloc général ; la rotation du bouton « envoi en cours » est coupée, commentaire l. 490).
- Test : `tests/test_xxl_icons.py` → `BaliseXxlIconTests.test_css_dedie_declare_les_classes_et_tailles` (vérifie la présence de la chaîne `prefers-reduced-motion` dans `icons.css`). Les deux autres blocs : non testés.

### 1.5 Statut jamais par la couleur seule
- Badges : bordure `1px solid currentColor` en plus de la couleur ; test `tests/test_badges_etat.py` → `StyleDesBadgesTests.test_each_level_has_a_style_that_never_relies_on_color_alone`.
- Les états portent un libellé texte ; le doré du kit n'a pas valeur de statut (`04_ARCHITECTURE_ICONES.md`).
- Limite : les messages `.message--success|info|warning|error` ne diffèrent que par la couleur de bordure gauche (constat de `01_AUDIT_ICONOGRAPHIQUE.md` §3.2) et le texte du message ; aucune icône de statut n'y a été ajoutée par ce chantier (non vérifié si une autre branche l'a fait).

### 1.6 Contrastes calculés
- Table complète : `docs/charte_couleurs_contrastes.md` (jetons clair et sombre, 41 paires de texte à 4,5:1 minimum, 9 éléments de composants à 3:1 minimum, sauf la bordure de carte volontairement discrète à 1,36:1 / 1,44:1, et `desactive`, exempté).
- Méthode : luminance relative sRGB (WCAG 2.x). Tests : `tests/test_charte_contrastes.py` (11 tests) : `test_chaque_paire_de_texte_de_la_charte_atteint_aa_dans_les_deux_themes`, `test_le_contour_de_champ_atteint_3_pour_1_sur_chaque_fond_dans_les_deux_themes`, `test_le_focus_est_visible_a_3_pour_1_sur_chaque_fond_et_sur_l_entete`, `test_le_jade_ne_porte_jamais_de_texte_blanc`, `test_le_texte_de_la_charte_sur_jade_et_menthe_est_lisible`, `test_le_corps_fait_au_moins_16_px`, etc. ; `tests/test_design_tokens.py`.
- Limite : les couleurs **réellement rendues** (superpositions, opacité, `filter`, images) ne sont pas mesurées ; seuls les jetons sont calculés. Les icônes `clair` et `sombre` ont des couleurs fixes : leur contraste avec le fond de la page n'est pas calculé (non vérifié).

### 1.7 Noms accessibles uniques des actions de lignes
- Six gabarits portent 15 liens `action-ligne`, tous avec un `aria-label` qui contient l'objet visé, par exemple `aria-label="Modifier le bail {{ b.designation }}"` (`md_locative/templates/md_locative/baux.html:22-24`). Gabarits : `baux.html` (3), `locataires.html` (2), `loyers.html` (3), `relances.html` (3), `referentiel_liste.html` (2), `md_extranet/templates/md_extranet/pages/extranet/list_extranet.html` (2). Reproduire : `grep -c "action-ligne"` sur ces fichiers.
- **Aucun test ne vérifie l'unicité de ces noms** (grep des libellés dans `tests/` : aucun résultat). L'unicité dépend de la désignation de l'objet : deux biens de même désignation donneraient deux noms identiques (non vérifié).

## 2. Ce qui n'est PAS vérifié

| Sujet | État |
|---|---|
| Lecteurs d'écran réels (VoiceOver, NVDA, JAWS, TalkBack) | non vérifié |
| Zoom à 200 % et reflow à 320 px de large | non vérifié (aucune capture ; `12_RAPPORT_FINAL.md` : responsive non évalué) |
| Navigation au clavier dans un navigateur (ordre de tabulation, piège de focus du panneau mobile, `inert`) | non vérifié ; seuls des tests de texte sur HTML/CSS/JS existent |
| Rendu visuel des icônes à 16–20 px (`changer-agence`, `types-travaux`) | non vérifié (`07_ICONES_COMPLEMENTAIRES.md`) |
| Mode sombre rendu | non vérifié ; jetons testés seulement |
| Contraste des variantes `clair`/`sombre` sur leur fond | non vérifié |
| Outil automatique (axe, Lighthouse, Pa11y) | non lancé |
| Contraste forcé (`forced-colors`) | une seule règle (`tableau.css:30`, `.tb-statut`) ; le reste de l'interface et le rendu : non vérifié |
| Annonce des messages dynamiques (`role="alert"` du résumé d'erreurs) | présence du `role` lue dans `templates/composants/resume_erreurs.html:6` ; annonce réelle non vérifiée |

## 3. Procédure de recette manuelle

Préparation : `DJANGO_DEBUG=true python manage.py runserver`, un compte gérant avec au moins un bail et un bien, navigateur à jour. Noter pour chaque étape OK / KO / remarque dans un tableau ; toute étape non faite reste « non vérifié ».

### 3.1 Clavier (sans souris, débrancher ou ne pas toucher le pointeur)
1. Ouvrir la page de connexion, appuyer sur Tab : le premier arrêt doit être le lien d'évitement (« aller au contenu »), visible. Entrée : le focus saute à `main`.
2. Tab dans le formulaire : l'ordre suit l'ordre visuel ; chaque contrôle montre un anneau net (3 px) ; aucun contrôle ne reste invisible.
3. Se connecter. Tab dans la coque : barre haute, menu, contenu. Vérifier que le menu latéral replié (touche de repli) reste utilisable et que l'infobulle apparaît au focus.
4. Liste des baux : parcourir les actions de ligne ; chaque lien est atteignable, l'anneau est visible, Entrée l'active.
5. Réduire la fenêtre à moins de 768 px : ouvrir le panneau mobile au clavier ; le focus entre dans le panneau, l'arrière-plan est inerte, Échap ferme et rend le focus au bouton d'ouverture.
6. Soumettre un formulaire invalide : le résumé d'erreurs reçoit le focus ; chaque lien d'erreur mène au champ.

### 3.2 VoiceOver (macOS : Cmd+F5 ; Safari)
1. Rotor (Ctrl+Option+U) → Repères : présence d'une navigation principale, d'un `main` unique, d'une recherche nommée.
2. Rotor → Liens, sur la liste des baux : les actions s'annoncent avec l'objet (« Modifier le bail … ») ; relever tout nom en double ou tout « lien » sans nom.
3. Parcourir une ligne avec Ctrl+Option+flèche droite : les icônes décoratives ne sont pas annoncées ; une icône seule annonce son `label`.
4. Provoquer une erreur de formulaire : l'alerte est annoncée sans action supplémentaire.
5. Bascule de thème et repli du menu : l'état (replié/déplié, clair/sombre) est annoncé.

### 3.3 Zoom et reflow
1. Chrome ou Safari à 200 % (Cmd +), fenêtre 1280 px : aucun contenu coupé, aucun chevauchement menu/contenu, aucune barre de défilement horizontale sur les pages courantes (tableau de bord, liste de baux, formulaire).
2. Largeur 320 px (outils de développement) : même contrôle ; les tableaux peuvent défiler dans leur conteneur mais pas la page.
3. Taille de texte du navigateur à 200 % (réglage, non zoom) : le corps (16 px) grandit et rien ne se tronque.
4. Activer « Réduire les animations » (macOS : Accessibilité → Affichage) : aucune translation ni rotation à l'écran.
5. Mode sombre : relever tout texte difficile à lire, toute icône `clair` illisible sur fond nuit.

Résultat à consigner dans `10_TESTS_VISUELS.md` ou un fichier de recette daté ; tant qu'il n'existe pas, tout ce chapitre reste « non vérifié ».
