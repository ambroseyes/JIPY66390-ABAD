# 02 — Inventaire de l'existant

Racine : worktree `audit-icones`. Exclusions : `XXL-LOCKIMMO_UI_Premium_V2/`, `docs/`, `tests/`, `.git/`, `migrations/`.

## 1. Volumes

| Élément | Nombre | Commande de reproduction |
|---|---|---|
| Gabarits `.html` (hors maquette et docs) | 153 (dont 32 dans `templates/`, 1 contenu dans `media/`) | `find . -name '*.html' -not -path './XXL*' -not -path './docs/*' -not -path './.git/*' \| wc -l` |
| Boutons `class="bouton…` | 105 | `grep -rc 'class="bouton' --include='*.html'` (somme) |
| Tableaux `<table` | 34 | idem avec `<table` |
| Inclusions de l'état vide | 21 | `grep -rn 'composants/etat_vide.html' --include='*.html'` |
| Inclusions « aucun résultat » | 13 | `grep -rc 'aucun_resultat'` |
| Pages de confirmation | 3 (`templates/confirmer_suppression.html`, `md_GED/templates/md_GD/confirmer.html:7`, `md_reg/templates/md_registre/confirmer.html:7`) | `grep -rn composants/confirmation` |
| Gabarits utilisant `badge_etat` | 10 | `grep -rc badge_etat --include='*.html'` |
| Indicateurs de tableau de bord | 9 | `annonces/indicateurs.py:56-88` |
| Entrées de navigation | 35 libellés : 6 groupes + 18 écrans imbriqués + 3 liens d'usage + 8 entrées de navigation locale | `core/navigation.py:30-41,81-91` |
| Icônes définies | 14 (`core/icones.py:8-23`) | — |
| Fichiers JS applicatifs | 6, 330 lignes (`static/js/`) | `wc -l static/js/*.js` |
| CSS applicatif | 1 fichier, 564 lignes (`static/css/serenity.css`) | `wc -l` |

## 2. Icônes SVG en ligne (la seule bibliothèque active)

| Identifiant actuel | Définition | Emplacements d'usage |
|---|---|---|
| `marque` | `core/icones.py:9` | `core/templates/core/_menu_principal.html:3` ; `templates/base_acces.html:18` |
| `accueil` | `:10-12` | groupe « Tableau de bord » (`core/navigation.py:31`) |
| `location` | `:13` | groupe « Location » (`navigation.py:32`) |
| `travaux` | `:14` | groupe « Travaux » (`navigation.py:35`) |
| `finance` | `:15` | groupe « Finance » (`navigation.py:36`) |
| `conformite` | `:16` | groupe « Conformité et documents » (`navigation.py:37`) |
| `analyse` | `:17` | groupe « Analyse » (`navigation.py:39`) |
| `compte` | `:18` | « Mon compte » (`navigation.py:43`) |
| `equipe` | `:19` | « Équipe » (`navigation.py:43`, visible si droit `EQUIPE_GERER`) |
| `aide` | `:20` | « Aide » (`navigation.py:44`) |
| `menu` | `:21` | `templates/base_app.html:20` |
| `fermer` | `:22` | `core/templates/core/_menu_principal.html:5` |
| `reduire` | `:23` | `_menu_principal.html:4` ; rotation CSS `serenity.css:208,254` |
| `recherche` | `:24` | `core/templates/core/_barre_haute.html:4` |

Total : 14 définies, 14 utilisées, 0 inutilisée. Les 18 écrans imbriqués et les 8 entrées de navigation locale n'ont pas d'icône (`Entree.icone` vide, `navigation.py:18`).

Rendu : `svg()` (`core/icones.py:27-31`) → `<svg class="icone …" viewBox="0 0 24 24" aria-hidden="true">` ; style `.icone` `serenity.css:198`.

## 3. Bibliothèques présentes et non utilisées

| Fichiers | Taille | Référencé par un gabarit/JS/CSS ? |
|---|---|---|
| `static/webfonts/fa-{brands,regular,solid}-*.{eot,svg,ttf,woff,woff2}` (15) | 2,7 Mo | Non |
| `static/css_root/fontawesome.css` (57 874 o), `all.min.css` (59 119 o) | 117 Ko | Non |
| `static/css_root/bootstrap.min.css` (159 702 o), `static/js_root/bootstrap.min.js` | — | Non |
| `static/js_root/jquery.min.js`, `htmx.min.js` | — | Non (hors périmètre icônes) |

Preuve : `grep -rnE "css_root|js_root|webfonts"` hors `docs/` et `tests/` ne renvoie que `static/css_root/*` lui-même ; les trois bases chargent uniquement `css/serenity.css`. Licence Font Awesome Free 5.15.4 consignée dans `docs/ops/INVENTAIRE_VISUELS.csv:256+`.

Classes `fa*` dans les gabarits, JS et Python : **0**. Classes `bi bi-` : 0. `material-icons` : 0.

## 4. Glyphes Unicode et pseudo-éléments

| Emplacement | Glyphe | Rôle |
|---|---|---|
| `static/css/serenity.css:279` | `›` | séparateur du fil d'Ariane (`.fil li + li::before`) |
| `serenity.css:325` / `326` | `▸` / `▾` | `summary.lien-seul` fermé / ouvert |
| `serenity.css:364` | `⚠︎` | titre du résumé d'erreurs (`.resume-erreurs__titre::before`) |
| `serenity.css:395` | texte « Erreur : » | préfixe `.erreur::before` (non graphique) |
| `serenity.css:470` / `471` | `▲` / `▼` | tri croissant/décroissant (`aria-sort`) |
| `md_locative/templates/md_locative/baux.html:18` | `→` | période du bail |
| `md_reg/templates/md_registre/pages/impressions/mandat-gest.html:128-129` | `•` | puces d'un document imprimé |
| `core/models.py:350`, `md_cptable/models.py:198`, `md_locative/loyers.py:14`, `abonnements/services.py:66` | `→` | texte de messages/commentaires Python |
| `core/maintenance.py:198`, `md_finance/simulation.py:4` | `×` | multiplication dans un texte |

Emojis : 0. Autres `content:` CSS : 0 (le seul `url()` de `serenity.css:126` est la police Inter).

## 5. Images

| Fichier | Statut |
|---|---|
| `annonces/static/img/{vector-132@2x,call@2x,social-media-icons@2x,iconly-bold-lock@2x}.svg` | 4 SVG, non référencés par un gabarit rendu |
| `accounts/static/images/` (mêmes 4 noms) | doublons, idem |
| `reinitialisation-du-mot-de-passe.html:68,87,104,106,109` | seul consommateur, relatif `img/…`, sans vue |

PNG/JPG/ICO dans le code applicatif : 0. Le favicon n'a pas été cherché dans les gabarits : non examiné.

## 6. JavaScript

`static/js/{coque-init,coque,formulaire,modale,soumission,theme}.js` : aucune création d'icône, aucun SVG, aucune classe d'icône. `coque.js` manipule `data-coque-*` (menu, réduire, fermer) ; `reduire` est tourné en CSS (`serenity.css:254`).

## 7. Composants d'interface (points d'injection d'icône)

| Composant | Fichier | Usages |
|---|---|---|
| État vide | `templates/composants/etat_vide.html` | 21 écrans |
| Aucun résultat | `templates/composants/aucun_resultat.html` | 13 |
| Actions de formulaire | `templates/composants/actions_formulaire.html` | formulaires |
| Confirmation | `templates/composants/confirmation.html` | 3 pages |
| Recherche de liste | `templates/composants/recherche_liste.html` | listes |
| En-tête triable | `templates/composants/en_tete_triable.html` | tableaux |
| Résumé d'erreurs | `templates/composants/resume_erreurs.html` | formulaires |
| Fil d'Ariane / navigation locale | `composants/fil_ariane.html`, `navigation_locale.html` | modules |
| Messages | `templates/messages_app.html` (inclus `base_app.html:25`) | toutes pages connectées |
| Pagination | `templates/pagination.html` (« Page précédente/suivante » en texte) | listes |
| Badge d'état | `core/templatetags/composants.py:121` | 10 gabarits |
| Pages d'erreur | `templates/{400,402,403,403_csrf,404,500}.html` | — |
| Pied de page | `core/templates/core/_pied_institutionnel.html` (liens sociaux = texte seul) | toutes |
