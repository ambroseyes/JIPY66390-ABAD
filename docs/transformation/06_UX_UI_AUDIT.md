# 06 — Audit UX/UI, design system, responsive, accessibilité

Date : 2026-12-22 · Branche `livraison/v2-premium`, HEAD annoncé 5cc835f (le dossier n'est pas un dépôt git dans cet environnement : le HEAD n'a pas été relu) · **Lecture seule** : aucun code, gabarit, CSS ni test modifié ; ce fichier est le seul écrit.
Méthode : lecture du code, `grep`, calcul des contrastes par script Python sans dépendance (`-I`). **Aucun navigateur n'était disponible** : tout ce qui exige un rendu est étiqueté **À VÉRIFIER**. La suite de tests complète n'a pas été lancée.
Statuts : CONFIRMÉ (lu dans le code) · VÉRIFIÉ (calculé ou prouvé par un test existant lu) · À VÉRIFIER · BLOQUÉ · REPORTÉ · DÉCISION ATTENDUE.

## 0. Synthèse

| N° | Gravité | Constat | Statut |
|---|---|---|---|
| UX-01 | Haute | `<title>` de `/compte/organisation/` contient du HTML : bloc `titre` jamais fermé, page copiée trois fois | CONFIRMÉ |
| UX-02 | Haute | `LOGIN_URL` non défini : `@login_required` nu et `LoginRequiredMixin` renvoient vers `/accounts/login/` (404) | CONFIRMÉ |
| UX-03 | Haute | Un test d'anonyme est une tautologie : il ne peut pas échouer (`tests/test_reacceptation_cgu.py:148`) | CONFIRMÉ |
| UX-04 | Moyenne | `id` dupliqués dans `_confirmation.html` (`motif`, `confirmation`) : le `label for` pointe sur le premier champ | CONFIRMÉ |
| UX-05 | Moyenne | Aucun test ne contrôle les `<title>` ni l'unicité des `id` des pages rendues | CONFIRMÉ |
| UX-06 | Moyenne | Fichiers statiques sans empreinte, sans compression ni minification ; cache WhiteNoise par défaut | CONFIRMÉ (réglages) / À VÉRIFIER (en-têtes réels) |
| UX-07 | Moyenne | Pas d'échelle typographique ni de jetons de rayon/ombre/z-index complets ; littéraux répétés | CONFIRMÉ |
| UX-08 | Moyenne | Pas de catalogue de composants documenté (docs/design-system ne traite que les icônes) | CONFIRMÉ |
| UX-09 | Moyenne | Gabarits hérités hors charte (Anima, Bootstrap/jQuery, `messages.html`) et actifs statiques morts (~3,4 Mo) | CONFIRMÉ |
| UX-10 | Moyenne | Pages d'erreur 500/400/`base_erreur` : sans lien d'évitement, sans thème sombre appliqué par script, `<style>` en ligne | CONFIRMÉ / À VÉRIFIER |
| UX-11 | Moyenne | Verrou de double soumission levé après 8 s : aucune garantie côté serveur dans ce périmètre | CONFIRMÉ (JS) / HYPOTHÈSE (serveur) |
| UX-12 | Basse | Messages de champ : seule la première erreur est affichée ; `autocomplete` partiel | CONFIRMÉ |
| UX-13 | Basse | `style="width: N%"` en ligne sur la jauge de profil | CONFIRMÉ |
| UX-14 | Basse | Jetons sombres déclarés deux fois (`@media` et `[data-theme=dark]`) | CONFIRMÉ |
| UX-15 | Info | Contrastes : toutes les paires de texte, de focus et de contour de champ atteignent le seuil WCAG AA dans les deux thèmes | VÉRIFIÉ |
| UX-16 | Info | Responsive : points de rupture, tableaux, cibles tactiles prouvés par tests de source seulement ; rendu réel non rejoué sur HEAD | À VÉRIFIER |
| UX-17 | Info | Couverture axe/clavier de L9 (2026-12-07) : 74 motifs, rôle gérant seulement, ni Firefox ni lecteur d'écran | À VÉRIFIER |
| UX-18 | Basse | Pas de CSP : pas de contrainte sur `style=` en ligne ni sur les scripts | CONFIRMÉ (absence dans `src/settings.py`) |

## 1. Design system

**Fichiers.** `static/css/serenity.css` (613 lignes, 46 160 o) porte les jetons (lignes 3-60 clair, 61-92 sombre système, 93-121 sombre forcé) et les composants de base. Satellites : `design-system/{acces,ecrans,ecrans-autres,formulaires,icons,impression,profils,tableau}.css` (0,7 à 2,5 Ko chacun), `static/xxl/brand.css` (1 174 o). Source de vérité des couleurs : `docs/charte_couleurs_contrastes.md`.

**Couverture réelle des jetons** (`static/css/serenity.css`) :

| Famille | Jetons | Lignes | Verdict |
|---|---|---|---|
| Couleurs | 21 sémantiques + 5 marque (`--xxl-*`) + entête, bandeau | 4-36 | Complet, clair et sombre |
| Espacements | `--espace-1…9` (0,25 à 4 rem) | 38-46 | Complet |
| Rayons | `--rayon` (1 rem), `--rayon-champ` (9 px) | 47-48 | Partiel : littéraux `0.5rem`, `0.375rem` (l.217, 435), `8px` (l.464), `999px` (l.451), `50%` |
| Ombres | `--ombre`, `--ombre-flottante` | 49-50 | Suffisant ; littéraux `0 0 0 1px` (l.431) pour l'anneau d'erreur |
| Durées | `--duree-courte`, `--duree` | 51-52 | Complet |
| Police | `--police` (Inter auto-hébergée 48 Ko, repli Arial) | 53 | Famille seulement |
| Typographie (tailles, interlignes, graisses) | **aucun jeton** | — | 34 déclarations `font-size` en littéral ; `0.9375rem` ×15, `0.875rem` ×5, `1.0625rem` ×4 (UX-07) |
| Z-index | **aucun jeton** | — | 5 occurrences littérales (`grep -c z-index`) |
| Cible tactile | `--cible-min: 2.75rem` (44 px) | 57 | Présent |

**Composants présents** (CSS) : boutons `.bouton`, `--secondaire`, `--danger`, `--danger-discret` ; champs `.champ`, `.champ--erreur`, `.case`, `.champ-mdp` ; modale `.modale`/`.dialogue` (`static/js/modale.js`, `<dialog>` natif) ; tableaux `.tableau-defilant` (serenity.css:443) ; badges `.badge`, `.badge--succes/attention` (l.450-455), `.tb-statut` ; notifications `templates/messages_app.html` (`role=alert` pour `error`, `status` sinon) ; état vide `.etat-vide` (ecrans.css) et `.etat-vide-metier` ; erreur `.resume-erreurs` + `templates/composants/resume_erreurs.html` ; chargement : `aria-busy` + `rotation-attente` (serenity.css:503) ; jauge `.jauge`. Gabarits partagés : `templates/composants/` (12 fichiers), `champ_formulaire.html`, `pagination.html`.

**Valeurs arbitraires répétées** (sources, hors jetons) :
- `style="` : 6 occurrences dans 6 fichiers ; seul `profils/templates/profils/_progression.html:5` est vivant (largeur dynamique de la jauge). Les 4 de `templates/code-messages/*.html` appartiennent à `messages.html`, non chargé par l'application (UX-09). Un test l'impose pour les gabarits qui étendent `base_app.html` : `tests/test_feuilles_de_style.py:67`.
- Hex en dur dans les templates : seulement `accounts/templates/accounts/reinitialisation-du-mot-de-passe.html:17-44` (page Anima orpheline, UX-09). Les gabarits de base portent zéro couleur en ligne (`tests/test_mode_sombre.py:22`).
- Hex dans les CSS hors jetons : `design-system/impression.css` (8, redéfinition volontaire des jetons à l'impression). `tests/test_design_tokens.py:119` interdit les littéraux de couleur hors bloc de jetons dans `serenity.css`.
- `px` : 54 occurrences dans `serenity.css` (41 × `1px`, 15 × `2px`, 8 × `3px` : bordures et anneaux ; 6 × `6px`, 3 × `50px`, 3 × `18px`, `8px`, `999px`) ; `brand.css` en `px` (340, 220, 52, 179).

**Doublons entre feuilles** : `.bouton`, `.carte`, `.lien-seul`, `.tableau__actions` redéfinis dans `ecrans.css` et `ecrans-autres.css` ; `.champ-groupe`, `.actions-formulaire`, `.section-form__titre` redéfinis dans `formulaires.css` ; `.types-compte__type` dans `acces.css` (détectés par comparaison des sélecteurs de tête de ligne avec `serenity.css`). Cause probable : surcharges par écran ; effet réel sur le rendu **À VÉRIFIER** (ordre de chargement dans `base_app.html:11-18`).

| N° | Gravité | Preuve | Statut | Correction proposée | Test de clôture |
|---|---|---|---|---|---|
| UX-07 | Moyenne | `static/css/serenity.css` : aucun `--taille-*`/`--police-*`/`--z-*`/`--rayon-s` ; 34 `font-size` littéraux | CONFIRMÉ | Ajouter échelle `--taille-1…6`, `--rayon-s/-pill`, `--z-barre/-modale/-voile` ; remplacer les littéraux | Étendre `tests/test_design_tokens.py` : aucun `font-size`/`border-radius`/`z-index` littéral hors bloc de jetons |
| UX-08 | Moyenne | `docs/design-system/00_INDEX.md`–`12_RAPPORT_FINAL.md` : 13 fichiers consacrés aux icônes, tests visuels et non-régression ; aucun ne décrit boutons/champs/tableaux/états | CONFIRMÉ (d'après les titres et l'index) | Écrire `docs/design-system/13_COMPOSANTS.md` : variantes, états (survol, focus, désactivé, erreur, chargement, vide), gabarit à inclure | Test de présence : chaque classe `.bouton*`, `.badge*`, `.message--*` est citée dans le catalogue |
| UX-14 | Basse | `serenity.css:61-92` et `93-121` : mêmes 28 valeurs écrites deux fois | CONFIRMÉ | Garder la duplication (limite du CSS pur) mais la générer ou la garder sous test | Déjà couvert : `tests/test_theme_l4.py:29` (palette forcée identique à la palette système) |

## 2. Gabarits

**Inventaire** (192 `.html` hors `staticfiles/`, `reports/html`, `docs/`, kit `XXL-LOCKIMMO_UI_Premium_V2/`) : `templates/` racine (base_app, base_acces, base_erreur, 400/402/403/403_csrf/404/500, composants ×12, messages, pagination…), `core` 21, `accounts` 20, `md_locative` 32, `md_cptable` 22, `md_reg`/`md_finance` 9 chacun, `md_GED` 8, `md_travaux` 6, `md_extranet` 6, `md_conformite` 5, `identites` 5, `comptes` 5, `profils` 4, `md_etat_lieu` 3.
**Héritage** : 103 + 3 gabarits étendent `base_app.html` (ou `base_erreur.html` pour un anonyme), 20 étendent `base_acces.html`, 1 `base_erreur.html`. Cohérent.
**Gabarit de base** (`templates/base_app.html`) : `lang="fr"` (l.3), viewport (l.5), `<title>{% block titre %}… · XXL-immo` (l.7), lien d'évitement en premier (l.22), landmarks `aside` (menu), `header.barre-haute`, `main#contenu`, pied institutionnel ; scripts `defer` ; `coque-init.js` bloquant dans `<head>` pour le thème sans clignotement.
**Un seul `<h1>`** : tous les gabarits qui étendent une base portent un `<h1>` ; deux en comptent 2 par grep, mais dans des branches `{% if %}/{% else %}` exclusives (`core/templates/core/document_juridique.html:8,21` ; `accounts/templates/reset_password/password_reset_confirm.html:7,16`) : VÉRIFIÉ par lecture. Tests : `corps.count("<h1") == 1` dans `tests/test_migration_{comptes,cptable,extranet,finance,travaux}.py` et `tests/test_documents_juridiques.py:242`.
**Titres de page** : tous les 103 gabarits ont un `{% block titre %}` ; **un seul** est cassé (UX-01).
**Labels, alt, aria** : `champ_formulaire.html` associe `label for`, `aria-describedby` (aide + erreur), `aria-invalid`, `fieldset/legend` pour les cases multiples ; `<img>` : une seule sans `alt` à la lecture ligne à ligne, `base_acces.html:36` (`alt=""`, décorative, légitime) ; 83 `<th scope>` sur 0 `<th>` sans scope ; `target="_blank"` sans `rel` : 0 ; gestionnaires `onclick=` en ligne : 0 ; `role=alert/status`/`aria-live` : 40 occurrences. Reste **À VÉRIFIER** : le nom accessible effectif de chaque champ (exige le DOM rendu).
**Navigation** : `menu_principal` (templatetag `navigation`), fil d'Ariane dans `.barre-haute__fil` (`block fil`), recherche globale dans la barre haute ; `tests/test_coque_v2.py` et `tests/test_navigation.py` verrouillent la structure (lien d'évitement premier, `aria-current`, groupes).

### UX-01 — `<title>` de `/compte/organisation/` contenant du HTML (cause trouvée)
- **Gravité** : Haute. **Statut** : CONFIRMÉ dans le code ; rendu observé sur le serveur d'après la mission, non rejoué ici (À VÉRIFIER après correctif).
- **Preuve** : `comptes/templates/comptes/organisation.html:3` ouvre `{% block titre %}Organisation<section aria-labelledby="invitations"><h2 …>` et **ferme le bloc seulement ligne 14**. Les lignes 3 à 14 sont un bloc de contenu (invitations, transfert, départ) collé par erreur dans le bloc `titre`. Les lignes 15-26 recommencent : `{% block fil %}{% fil_ariane … %}Organisation{% endfil_ariane %}` suivi **de la même copie** des sections. Le vrai contenu est aux lignes 27-47 (troisième copie, avec `<h1>`). Le fichier compte donc trois fois « Invitations en attente », « Transférer la propriété » et « Quitter l'organisation ».
- **Effets** : (1) `<title>` = « Organisation<section …<form …> · XXL-immo » (le navigateur affiche le texte brut) ; (2) la copie du bloc `fil` est rendue **dans la barre haute** (`base_app.html:32`) : formulaires de transfert de propriété et de départ en double, jusque dans le fil d'Ariane ; (3) `id` `invitations`, `transfert`, `depart`, `membre_id`, `mot_de_passe`, `motif`, `confirmation` dupliqués : un `label for` active le champ de la barre haute, pas celui du contenu ; les lecteurs d'écran lisent le formulaire de transfert deux fois.
- **Correction** : ligne 3 → `{% block titre %}Organisation{% endblock %}` ; supprimer les lignes 4-14 ; ligne 15 → `{% block fil %}{% fil_ariane etape1="Mon compte" url1="accounts_mon_compte" %}Organisation{% endfil_ariane %}{% endblock %}` ; supprimer les lignes 16-26 ; garder 27-47.
- **Test de clôture** : `GET /compte/organisation/` en propriétaire : `re.search(r"<title>([^<]*)</title>")` ne contient ni `<` ni `>` ; `id="transfert"` n'apparaît qu'une fois ; aucun `<form` dans `.barre-haute` ; `<h1` ×1.

### UX-05 — Aucun garde-fou global sur les titres et les `id`
- **Preuve** : seuls `tests/test_independent_review_fixes.py:421` et `tests/test_second_review_fixes.py:339` testent un `<title>` précis ; `tests/test_migration_comptes.py:72` ne compte que `<h1` (1 sur la page d'organisation : le défaut passe). Aucun test ne cherche d'`id` dupliqué.
- **Correction** : test paramétré sur toutes les routes GET atteignables (`tests/test_vues_atteignables.py` en fournit déjà la liste) : `<title>` sans `<`, `id` uniques, un `<main>`, un `<h1>`.
- **Statut** : CONFIRMÉ. **Gravité** : Moyenne.

### UX-04 — `_confirmation.html` réutilise des `id` fixes
- **Preuve** : `comptes/templates/comptes/_confirmation.html:2,4` : `id="motif"`, `id="confirmation"` ; inclus dans une boucle par membre (`organisation.html:35,38`) et dans plusieurs formulaires de la page. Un `id` par formulaire est requis.
- **Correction** : suffixer par un paramètre d'inclusion (`with prefixe="promouvoir-{{ a.pk }}"`). **Test** : unicité des `id` sur la page d'organisation avec ≥ 2 membres. **Statut** : CONFIRMÉ. **Gravité** : Moyenne.

## 3. Formulaires

- **Double soumission** (`static/js/soumission.js`) : écouteur `submit` global ; si `form.dataset.envoye === "1"`, `preventDefault()`. Le bouton reste actif, reçoit `aria-busy`, un `<p role="status" class="visuellement-cache">` annonce « Envoi en cours… ». Exclusions : méthode ≠ POST, `data-sans-verrou`, `target` ≠ `_self`. Chargé en `defer` par `base_app.html` et `base_acces.html`. Tests : `tests/test_soumission.py` (existence, bouton actif, opt-out, `prefers-reduced-motion`, chargement différé dans les deux coques) : VÉRIFIÉ à la source, **pas dans un navigateur** (À VÉRIFIER : clic double réel, retour arrière, `pageshow`). Un banc d'essai existe : `docs/ux/verification/soumission_banc_d_essai.html`.
- **UX-11** (Moyenne) : le verrou est levé après `DELAI_DE_DEVERROUILLAGE_MS = 8000` (soumission.js:10-11,32-39). Sur un réseau lent, un second envoi part après 8 s. La protection serveur (idempotence) n'a pas été auditée ici : HYPOTHÈSE de risque pour les écrans à effet financier (paiements, loyers, écritures). **Correction** : jeton d'idempotence ou contrainte d'unicité côté serveur pour ces écrans ; garder le verrou comme confort. **Test de clôture** : deux POST identiques consécutifs → un seul enregistrement.
- **Messages d'erreur accessibles** : `champ_formulaire.html` pose `aria-invalid="true"` et `aria-describedby` sur le champ, `<p class="erreur" id="erreur-…">` ; `static/js/formulaire.js:8-12` donne le focus au résumé d'erreurs `[data-resume-erreurs]` ; `tests/test_pages_acces.py:119` vérifie que chaque erreur renvoie par lien vers son champ. VÉRIFIÉ (source).
- **UX-12** (Basse) : `champ_formulaire.html` n'affiche que `field.errors|first` ; les autres erreurs du même champ sont perdues. **Correction** : boucle sur les erreurs. **Test** : champ avec deux erreurs → deux messages.
- **`autocomplete`** : `accounts/forms.py:46-56` applique une table nom→valeur (`username`, `current-password`, `new-password`, `given-name`) ; `core/forms.py:23-28`, `md_cptable/forms.py:73`, `identites/verifier.html:13`. Absent ailleurs (formulaires métier : nom, adresse, téléphone, e-mail des locataires) : WCAG 1.3.5 concerne les champs relatifs à l'utilisateur ; les formulaires de saisie de tiers sont hors de ce critère. `autocomplete="off"` sur le formulaire de réinitialisation (`reset_password/password_reset_form.html:10`) est à écarter pour un champ e-mail (HYPOTHÈSE : gêne l'aide à la saisie). **Statut** : CONFIRMÉ.
- **`inputmode`** : `accounts/forms.py:56` (table), `md_finance/forms.py:29-33`, `forms_portefeuille.py:15-16`, `comptes/evolution.html:14` (SIRET). Cohérent pour les montants ; absent des autres champs numériques (loyers, surfaces) : À VÉRIFIER au cas par cas.
- **Validation serveur** : `novalidate` sur 13 formulaires (validation navigateur remplacée par le résumé d'erreurs serveur, voulu) ; `required` natif ailleurs. La validation reste côté serveur : VÉRIFIÉ par la présence de tests de formulaires (`test_invalid_update_forms.py`, `test_entry_validation.py`), non relus ligne à ligne.
- **UX-13** (Basse) : `profils/templates/profils/_progression.html:5` `style="width: {{ progression.pourcentage }}%"`. Valeur dynamique (entier calculé côté serveur) ; remplacer par `<progress>` ou une classe `w-NN`, sinon bloquera une CSP future (UX-18).

## 4. Responsive

**Prouvé par des tests de source** (lecture des fichiers, pas de rendu) :
| Sujet | Test | Ce qui est vérifié |
|---|---|---|
| Viewport | `tests/test_responsive_p2.py:24-32` | Chaque base déclare `width=device-width` ; jamais `user-scalable=no` ni `maximum-scale` |
| Points de rupture | `test_responsive_p2.py:34-36` | La feuille contient un seuil petit écran et un seuil téléphone |
| Largeurs forcées | `test_responsive_p2.py:38` | Aucune feuille n'impose une largeur > 320 px |
| Tableaux | `test_responsive_p2.py:49-64` ; `tests/test_mobile.py:35` | Tout gabarit avec `<table>` est dans `.tableau-defilant` nommé ; le conteneur défile en `overflow-x` et rogne le texte masqué |
| Fil d'Ariane, nom d'agence | `test_responsive_p2.py:67-78` | Retour à la ligne plutôt que rognage |
| Menu mobile | `test_mobile.py:56-70` ; `test_responsive_p2.py:79` | Panneau coulissant seulement avec script ; Échap ferme et rend le focus |
| Cibles tactiles | `test_mobile.py:49,73,87,99` ; `test_responsive_p2.py:86` | Liens de tri, lien d'évitement, champs ≥ 44 px (`--cible-min`) |

**Points de rupture réels** (`@media` dans `serenity.css` : 278 `min-width:48rem`, 415 `min-width:56rem`, 553 `min-width:48rem`, 575 `max-width:47.99rem`, 601 `max-width:40rem`, 611 `prefers-reduced-motion` ; `ecrans*.css` `max-width:40rem` ; `profils.css:17` `max-width:48rem`). Ruptures : 40, 48, 56 rem (640/768/896 px), toutes en `rem` (suivent le zoom du texte). Aucune requête `orientation`/`hover`/`pointer` : orientation paysage sur téléphone **À VÉRIFIER** (barre haute et menu coulissant).
**Mesures réelles antérieures** : `docs/ux/verification/L9_MESURES.md` (2026-12-07, Playwright/Chromium 151 et WebKit 26.5) : 0 défilement horizontal à 320/375/768 px sur 74 à 125 motifs de page, 0 cible < 44 px (Chromium). Ces mesures datent d'avant HEAD (les corrections de L9 sont postérieures à elles-mêmes mais l'état actuel n'a pas été rejoué) : **À VÉRIFIER** sur HEAD, en particulier `/compte/organisation/` (UX-01 ajoute trois blocs de formulaires dont un dans la barre haute : risque de débordement en 320 px).
**UX-16** : statut À VÉRIFIER. **Correction** : rejouer `docs/ux/verification/mesure_responsive.py` et `mesure_mobile.py` sur HEAD avec la page d'organisation et les rôles non-gérant. **Test de clôture** : 0 débordement horizontal à 320 px sur toutes les routes, rapport joint.

## 5. Accessibilité WCAG 2.2 AA

**Contrastes calculés** (script `-I` sans dépendance, formule WCAG 2.x, jetons de `serenity.css` ; seuils : 4,5 texte, 3 composants) :

| Paire | Clair | Sombre |
|---|---|---|
| texte / fond | 14,38 | 14,38 |
| texte / surface | 15,84 | 10,52 |
| texte / surface-douce | 13,20 | 8,68 |
| texte / teinte | 12,92 | 8,34 |
| texte-secondaire / fond · surface · surface-douce | 5,86 · 6,45 · 5,38 | 9,62 · 7,04 · 5,81 |
| discret / surface · surface-douce | 6,45 · 5,38 | 5,91 · 4,87 |
| primaire / fond · surface · teinte | 5,90 · 6,50 · 5,30 | 8,91 · 6,52 · 5,16 |
| sur-primaire / primaire (bouton) · survol | 6,50 · 9,22 | 8,91 · 10,41 |
| sur-danger / danger (bouton) | 6,72 | 8,03 |
| danger / surface · fond | 6,72 · 6,10 | 5,87 · 8,03 |
| succès · alerte · info / surface | 6,50 · 6,64 · 7,14 | 6,87 · 6,37 · 6,21 |
| sur-entête / entête · survol | 9,88 · 7,15 | (entête sombre non calculée : jeton sans paire « sur-entête » dédiée en sombre) |
| bandeau-texte / bandeau-fond | 11,85 | 9,76 |
| focus / fond · surface | 8,97 · 9,88 (≥ 3) | 8,91 · 6,52 (≥ 3) |
| bordure-champ / fond · surface | 3,44 · 3,79 (≥ 3) | 5,51 · 4,03 (≥ 3) |

**Paires sous seuil, sans conséquence** : `bordure`/surface 1,36 (clair) et 1,44 (sombre) : bordure décorative de carte, non requise par WCAG 1.4.11 car le champ a sa propre bordure `bordure-champ` ; `desactive`/surface 2,98 clair : composants désactivés exemptés (1.4.3, 1.4.11). Lignes `texte/primaire` (2,44 ; 1,61) : paire non utilisée par la charte (`sur-primaire` est employé).
**UX-15** : VÉRIFIÉ (calcul) et déjà verrouillé par `tests/test_charte_contrastes.py:35-65` et `tests/test_design_tokens.py:71-95`. **Non calculé** : couleurs d'état sur `surface-douce`/`teinte` (alerte, info), texte sur survol de ligne, couleur des liens dans le pied institutionnel, `placeholder` du champ de connexion (`accounts/forms.py:122,128` utilisent des placeholders ; leur couleur n'est pas définie par jeton dans ce qui a été lu) : À VÉRIFIER.

**Autres critères**
- **Focus visible** : `:focus-visible { outline: 3px solid var(--couleur-focus); outline-offset: 2px }` (serenity.css:169) ; variantes l.240, 254, 400, 438, 528, 547 ; `outline: none` : **0 occurrence** dans toutes les feuilles. WCAG 2.4.7 et 2.4.11 (focus non masqué) : le lien d'évitement apparaît à `top: var(--espace-2)` au focus (l.181-185). Clavier réel : L9 a mesuré 0 arrêt sans indicateur sur 12 pages (Chromium) ; À VÉRIFIER sur HEAD.
- **Lien d'évitement** : `base_app.html:22`, `base_acces.html`, cible `#contenu` (`main`) ; absent de `base_erreur.html` et des pages 400/500 (UX-10).
- **Mouvement réduit** : `@media (prefers-reduced-motion: reduce)` neutralise animations, transitions et `scroll-behavior` (serenity.css:611-613) ; compléments `icons.css:21`, `tableau.css:26` ; test `tests/test_soumission.py:35` pour l'indicateur de chargement. VÉRIFIÉ (source).
- **Contraste forcé** : seul `tableau.css:27` traite `forced-colors` ; le reste est À VÉRIFIER sous Windows.
- **Cibles (WCAG 2.5.8)** : jeton `--cible-min` 44 px, tests ci-dessus.
- **Zone de texte défilante** : `.texte-defilant` focalisable (l.547), sain pour 2.1.1.
- **Langue** : `lang="fr"` dans les trois bases et les pages 400/500. **Sans `lang`** : `accounts/templates/accounts/reinitialisation-du-mot-de-passe.html`, `templates/error-pages/404_page.html`, `md_reg/templates/md_registre/pages/impressions/mandat-gest.html` (les deux premiers orphelins, voir UX-09 ; le troisième est un gabarit d'impression : à corriger si servi).
- **Lecteur d'écran** : jamais testé (L9, « Ce qui n'a PAS été mesuré »). **UX-17** À VÉRIFIER : VoiceOver/NVDA sur connexion, formulaire de bail, page d'organisation.

## 6. Pages 404/500, d'erreur et connexion

- **404/403/400/402/500** : `templates/404.html` étend `base_app.html` si connecté, sinon `base_erreur.html` (une seule règle `request.user.is_authenticated|yesno`), `h1`, bouton retour. `500.html` et `400.html` sont **volontairement autonomes** (aucune balise de gabarit : `tests/test_error_pages.py:99-107`). `core.erreurs.erreur_500` (src/urls.py:12) gère aussi le 503 Redis. Tests : 404 sans écho de l'URL, sans détail technique, menu conservé pour l'utilisateur connecté, 403/400/500 sans fuite.
- **UX-10** (Moyenne) : `base_erreur.html` et `500.html`/`400.html` n'ont ni lien d'évitement ni `coque-init.js` : le thème sombre ne s'applique que par `prefers-color-scheme` (les jetons le prévoient, `serenity.css:61`) ; mais `brand.css` n'inverse le logo que sous `[data-theme="dark"]` (brand.css:4-12) : sur `base_erreur.html`, un appareil sombre peut afficher la variante claire du logo sur fond sombre (À VÉRIFIER : dépend de l'usage de `xxl_brand` dans `base_erreur`, non présent à la lecture). `500.html:7` et `400.html` portent un `<style>` en ligne (choisi pour l'autonomie). **Correction** : ajouter `<a class="lien-evitement" href="#contenu">` à `base_erreur.html` ; garder les pages autonomes mais copier le jeton de police. **Test** : `corps` de la 404 anonyme contient `href="#contenu"`.
- **404 de connexion (cas de la mission) — UX-02, Haute, CONFIRMÉ** :
  - `src/settings.py` ne définit ni `LOGIN_URL` ni `LOGIN_REDIRECT_URL` (`grep -n "LOGIN" src/settings.py` ne trouve que `core.reacceptation.ReacceptationMiddleware`, l.148). Valeur par défaut de Django : `/accounts/login/`.
  - La page de connexion est servie à la racine : `accounts/urls.py:9` `path('', views.accounts_login, name="accounts_login")` ; aucune route `accounts/login/` n'existe.
  - `accounts/views_reacceptation.py:26` et `:47` utilisent `@login_required` **sans** `login_url` ; idem pour les classes à `LoginRequiredMixin` (`md_cptable/views.py:103-573`, 18 classes ; `md_conformite/views.py:237`). Le reste du code passe `login_url=LOGIN`/`"accounts_login"` (core, profils, md_conformite) : l'oubli est localisé mais réel.
  - Conséquence : un utilisateur dont la session expire sur la page de réacceptation des CGU, ou sur les écrans du plan comptable, arrive sur un 404 au lieu de la connexion.
  - **Correction** : `LOGIN_URL = "accounts_login"` dans `src/settings.py` (corrige les cas nus d'un coup) ; en plus, passer `login_url` explicite aux deux vues de réacceptation.
  - **Test de clôture** : client anonyme `GET reverse("reacceptation_cgu")` et `GET` de chaque URL `md_cptable` → `302` dont `Location` commence par `/?next=` ; suivre la redirection → 200.
- **UX-03 — test tautologique (Haute pour la confiance dans la suite)** : `tests/test_reacceptation_cgu.py:148` : `self.assertIn("login", Client().get(reverse(PAGE_METIER))["Location"].lower() + "login")`. La chaîne `"login"` est ajoutée à droite : l'assertion est toujours vraie, quelle que soit la redirection. Il masque UX-02 pour les pages métier. **Correction** : `assertTrue(location.startswith(reverse("accounts_login")))` et, pour l'acceptation, `reverse("reacceptation_cgu")` anonyme → même redirection ; **test de clôture** : l'assertion échoue si `LOGIN_URL` est retiré (à démontrer en rouge avant la correction).
- **Connexion** (`accounts/templates/accounts/login.html`, `accounts/views.py:105-134`) : `novalidate`, `autocomplete` `username`/`current-password` (`accounts/forms.py:122,128`), bascule « afficher le mot de passe » (`formulaire.js`), message `role="status"` quand `?next=` est présent (l.10), réponse 429 avec message sur trop de tentatives (`tests/test_login_throttle.py`), message d'identifiants incorrects unique (`MESSAGE_IDENTIFIANTS_INCORRECTS`, pas d'énumération : `tests/test_inscription_sans_enumeration.py`). CLS de la page : corrigé en L9. Reste À VÉRIFIER en navigateur : ordre de tabulation, gestionnaire de mots de passe.

## 7. Performance frontend

| Ressource | Octets | Remarque |
|---|---|---|
| `static/css/serenity.css` | 46 160 | non minifiée, commentée |
| 8 feuilles `design-system/*.css` | 13 000 (0,7-2,5 Ko chacune) | 6 requêtes CSS supplémentaires par page (`base_app.html:10-18`) |
| `static/xxl/brand.css` | 1 174 | |
| 7 scripts `static/js/*.js` | 17 000 | 5 chargés en `defer` + `coque-init.js` bloquant (1 964 o) |
| Police `fonts/inter-latin-variable.woff2` | 48 432 | auto-hébergée, `preload`, `font-display: swap` (testé : `tests/test_charte_contrastes.py:93`) |
| Illustration de connexion | 30 604 (768 px) / 89 458 (1536 px) | WebP, `srcset`, `loading="lazy"` |
| Icônes `static/xxl-icons/` | 768 Ko au total | servies à l'unité via `xxl_icon` (sprite) |
| **Hérités** `static/css_root` + `js_root` | 276 Ko + 188 Ko | Bootstrap, jQuery, htmx, Font Awesome ; **seule** référence : `accounts/templates/email-login/send-login.html:11-34` |
| **Hérités** `static/webfonts` + `slick` | 2,7 Mo + 28 Ko | Font Awesome et slick : aucune référence trouvée hors fichiers `static/` |

- **UX-06** (Moyenne) : `STORAGES['staticfiles']` = `StaticFilesStorage` (src/settings.py:257-260) : **pas d'empreinte dans les noms de fichiers**, pas de compression pré-calculée ; aucun réglage `WHITENOISE_*` dans `src/` (`grep -rn WHITENOISE src` vide) : WhiteNoise applique son `max_age` par défaut (60 s hors DEBUG, d'après sa documentation : À VÉRIFIER dans les en-têtes réels). Conséquence : les 17 fichiers CSS/JS sont revalidés chaque minute et on ne peut pas les mettre en cache longtemps. **Correction** : `whitenoise.storage.CompressedManifestStaticFilesStorage` en production (après avoir vérifié que `{% static %}` est partout utilisé : `tests/test_feuilles_de_style.py:125` contrôle déjà les références cassées), `WHITENOISE_MAX_AGE` long pour les fichiers à empreinte. **Test de clôture** : `collectstatic` produit des noms à empreinte ; `curl -I` d'un CSS renvoie `Cache-Control: max-age=31536000, immutable` et `Content-Encoding: br|gzip`.
- **Minification** : aucune (CSS ni JS). Gain estimé hors mesure ; avec la compression, la différence est faible pour 46 Ko : priorité inférieure à l'empreinte de cache. HYPOTHÈSE.
- **Poids mesuré antérieurement** : accueil 115,2 Ko sans compression, FCP/LCP 52 ms en local (L9, **non représentatif du terrain**, de l'aveu du rapport).
- **`staticfiles/`** (5,2 Mo dans l'arbre) est **périmé** : son `css/serenity.css` pèse 19 427 o contre 46 160 pour la source (`cmp` : différent). Ne pas le servir ni le livrer tel quel : relancer `collectstatic` au déploiement. Statut : CONFIRMÉ (artefact local, probablement ignoré par git : non vérifié).

## 8. UX-09 — Héritage hors charte à retirer

| Élément | Preuve | Problème |
|---|---|---|
| `accounts/templates/accounts/reinitialisation-du-mot-de-passe.html` | l.3-44 | Export Anima : pas de `lang`, `viewport=1280`, favicon distant `animaproject.s3.amazonaws.com`, thèmes MUI en hex ; **non routé** (`tests/test_acces_l3.py:112` le tolère comme « orphelin ») |
| `accounts/templates/email-login/send-login.html` | l.11-34 | Charge Bootstrap, Font Awesome, htmx, jQuery ; `{% block title %}` d'un ancien système (« MD_EXTRANET ») ; utilisé comme gabarit de courriel par `accounts/utility/function.py:19` : les feuilles ne servent pas dans un courriel |
| `templates/messages.html` + `templates/code-messages/*.html` | `style="margin-top: 25px;line-height: 25px;"` ; classes Bootstrap `alert alert-danger` | Remplacés par `messages_app.html` ; seule consommation : `tests/test_legacy_hardening.py:455` |
| `templates/error-pages/404_page.html` | sans `lang`, sans référence trouvée | Doublon de `templates/404.html` |
| `static/css_root`, `static/js_root`, `static/webfonts`, `static/slick` | §7 | ≈ 3,2 Mo livrés sans usage |
- **Gravité** : Moyenne (poids, surface d'attaque jQuery/Bootstrap anciens, dette). **Statut** : DÉCISION ATTENDUE sur `send-login.html` (le courriel doit-il être refait ? hors périmètre UX de l'application) ; le reste CONFIRMÉ. **Test de clôture** : `tests/test_feuilles_de_style.py` (orphelins) passe après suppression ; aucune route ne rend plus de gabarit sans `lang`.

## 9. UX-18 — Absence de politique de contenu
`grep -in "csp\|content-security" src/settings.py` : rien. Les `style=` (UX-13) et le `<style>` de `500.html`/`400.html` n'ont donc pas de coût aujourd'hui, mais bloqueront une CSP stricte. **REPORTÉ** au chantier sécurité (hors périmètre UX) ; noter la dépendance.

## 10. Plan de clôture proposé (ordre)
1. UX-01 (gabarit organisation) + UX-05 (test global titres/`id`) : correctif de quelques lignes, test d'abord en rouge.
2. UX-02 + UX-03 : `LOGIN_URL`, test non tautologique ; vérifier à la main le lien de réacceptation sur le serveur.
3. UX-04 (`id` uniques), UX-12 (erreurs multiples), UX-10 (lien d'évitement des pages d'erreur).
4. UX-06 (empreinte + compression + cache) ; UX-09 (suppression des actifs morts, après décision sur le courriel).
5. UX-07/UX-08 (échelle typographique et catalogue de composants) : lot de design system.
6. UX-16/UX-17 : rejouer axe, clavier et mobiles sur HEAD avec un navigateur, puis un passage VoiceOver/NVDA (aucun n'est disponible ici).

## 11. Limites
Aucun rendu réel ; DOM calculé par lecture des gabarits (le contenu de `menu_principal`, `barre_haute` et du pied institutionnel, générés par templatetags, n'a pas été relu intégralement) ; `git` indisponible, HEAD non vérifié ; serveur 192.168.88.148 et GitHub non consultés ; suite de tests non exécutée (les verdicts « VÉRIFIÉ par test » reposent sur la lecture de l'assertion, pas sur son exécution).
