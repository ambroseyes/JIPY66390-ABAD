# 09 — Performance

Date : 2026-12-21. Branche `ui/docs`. Mesures prises dans le worktree `ui-docs` (macOS). Aucun chargement de page n'a été chronométré dans un navigateur : les chiffres ci-dessous sont des **tailles de fichiers**, pas des temps. Tout temps de chargement, LCP ou score Lighthouse est **non vérifié**.

## 1. Poids mesurés

Deux unités, pour ne pas confondre : `wc -c` = octets exacts du contenu ; `du -sh` = espace disque occupé (blocs de 4 Kio, arrondis vers le haut, toujours ≥ au contenu). Ce qui passe sur le réseau est le contenu (`wc -c`), avant compression.

| Élément | Commande | Mesure |
|---|---|---|
| Sprite des icônes | `wc -c static/xxl-icons/sprite.svg` | 13 762 o (2 213 o en `gzip -9`) |
| Un SVG clair | `wc -c static/xxl-icons/clair/immeuble.svg` | 680 o |
| Dossier `static/xxl-icons/` — contenu | `find static/xxl-icons -type f -print0 \| xargs -0 cat \| wc -c` | 82 827 o (187 fichiers = 62 icônes × 3 variantes + `sprite.svg`) |
| Dossier `static/xxl-icons/` — disque | `du -sh static/xxl-icons` | 760 Kio (≈ 248 Kio par variante) |
| Une variante, contenu | `cat static/xxl-icons/<v>/*.svg \| wc -c` | clair 26 610 o · sombre 26 610 o · mono 15 845 o |
| Feuilles `css/design-system/*.css` | `wc -c static/css/design-system/*.css` | `icons.css` 1 842 · `tableau.css` 2 408 · `ecrans.css` 2 414 · `ecrans-autres.css` 1 938 · total 8 602 o (2 715 o en gzip) |
| `static/css/serenity.css` | `wc -c static/css/serenity.css` | 43 797 o (10 324 o en gzip) |
| `static/xxl/brand.css` | `wc -c static/xxl/brand.css` | 1 174 o |

Le sprite est 62 symboles dans un seul fichier (13,4 Kio) ; les variantes `clair`/`sombre` sont des fichiers séparés servis par `<img>` : seules les icônes réellement affichées sont téléchargées.

## 2. Ce qui est chargé, page par page

Lecture directe des gabarits (`grep -n "stylesheet\|<script" templates/base_*.html`).

| Gabarit | Feuilles de style | Scripts |
|---|---|---|
| `templates/base_app.html` | `css/serenity.css`, `xxl/brand.css`, `css/design-system/{icons,tableau,ecrans,ecrans-autres}.css` | `js/coque-init.js` (bloquant, en tête), puis `modale.js`, `soumission.js`, `coque.js`, `formulaire.js`, `theme.js` (tous `defer`) |
| `templates/base_acces.html` | `css/serenity.css`, `xxl/brand.css` | `js/coque-init.js` (bloquant), puis `soumission.js`, `formulaire.js`, `theme.js` (`defer`) |
| `templates/base_erreur.html` | `css/serenity.css`, `xxl/brand.css` | aucun |

Poids CSS d'une page de l'application : 43 797 + 1 174 + 8 602 = **53 573 o** avant compression ; d'une page d'accès : 44 971 o. Poids des 6 scripts de la coque : `wc -c static/js/*.js` = 16 940 o au total (tous les `static/js/*.js` ; non réparti par page).

Constat à surveiller : `base_acces.html` ne charge pas `icons.css`, alors que `accounts/templates/accounts/inscription_fermee.html` (qui étend `base_acces.html`) appelle `{% xxl_icon %}`. L'icône garde sa taille (attributs `width`/`height` du gabarit) mais perd les règles `.xxl-icon` (`display`, `vertical-align`). Effet visuel : non vérifié.

## 3. Aucune dépendance JavaScript ajoutée
- Le chantier n'ajoute ni ne modifie aucun fichier `.js` (`git diff --stat 2dde0c0..HEAD -- '*.js'` : vide) : le sprite est référencé par `<svg><use href=…>` ; la balise `xxl_icon` est du Python (`core/templatetags/xxl_icons.py`).
- Seule modification de `pyproject.toml`/`uv.lock` sur la plage `2dde0c0..HEAD` : le commit `fe4a67c` ajoute **Playwright comme dépendance de développement** (88 lignes dans `uv.lock`), non installée en production.
- Aucune ressource distante dans les SVG (test : `tests/test_xxl_icons.py` → `test_sprite_local_complet_et_sans_ressource_distante`, `test_aucun_svg_ne_porte_police_script_ou_image`) ; aucune police distante (`tests/test_charte_contrastes.py` → `test_aucune_police_distante_et_font_display_swap`).

## 4. Effet de cache
- Le sprite est une ressource externe : le navigateur le télécharge une fois puis le réutilise entre les pages, tant que son URL ne change pas. Alternative écartée par le projet : SVG en ligne dans chaque page (l'API historique `{% icone %}` de `core/icones.py` l'est encore pour le menu).
- En-têtes de cache réellement émis : **non vérifié** (aucun serveur lancé ; WhiteNoise est dans la chaîne, `src/settings.py:152`, ses valeurs par défaut n'ont pas été mesurées).
- Avec `StaticFilesStorage` (configuration actuelle, voir §5), l'URL ne change pas quand le fichier change : un sprite modifié peut rester en cache chez le visiteur. Avec un stockage à noms versionnés, l'URL change à chaque modification.

## 5. Statiques versionnés : compatibilité et réserve

Configuration lue dans `src/settings.py:240-256` : `STORAGES['staticfiles']` = `django.contrib.staticfiles.storage.StaticFilesStorage` (pas de noms versionnés), `STATIC_ROOT` = `DJANGO_STATIC_ROOT` ou `<racine>/staticfiles`. Le `Dockerfile` et `scripts/ci.sh` (étape 4/6) lancent `collectstatic`.

- Le gabarit `templates/components/xxl_icon.html` passe par `{% static %}` : compatible avec un stockage versionné. Test : `tests/test_xxl_icons.py` → `ComposantIconeTests.test_sans_stockage_versionne` (vérifie seulement le cas **non** versionné).
- **Réserve vérifiée par essai** (2026-12-21, venv du dépôt principal, aucune écriture dans le dépôt) :
  - `DJANGO_DEBUG=true DJANGO_STATIC_ROOT=<tmp> python manage.py collectstatic --noinput` avec la configuration actuelle : **réussit** (« 379 static files copied …, 5 skipped due to conflict »).
  - Même commande avec `ManifestStaticFilesStorage` substitué (fichier de réglages temporaire, supprimé ensuite) : **échoue** — `The file 'js_root/bootstrap.min.js.map' could not be found`, car `static/js_root/bootstrap.min.js` se termine par `//# sourceMappingURL=bootstrap.min.js.map` et le `.map` n'est pas dans le dépôt (`static/css_root/bootstrap.min.css` référence de même `bootstrap.min.css.map`).
  - Donc la formulation exacte est : *`collectstatic` échoue dans ce dépôt dès que l'on active un stockage à manifeste, à cause de `bootstrap.min.js.map` ; il n'échoue pas avec la configuration actuelle.* Le seul consommateur de ces fichiers Bootstrap est le gabarit d'e-mail `accounts/templates/email-login/send-login.html` (voir `11_NON_REGRESSION.md`, section Font Awesome).
  - Les 5 fichiers « skipped due to conflict » n'ont pas été identifiés (non vérifié).

## 6. Font Awesome : plus chargé par une page, encore dans le dépôt

Mesures (`find <dossier> -type f -print0 | xargs -0 cat | wc -c`, et `du -sh`) :

| Élément | Contenu | Disque |
|---|---|---|
| `static/webfonts/` (15 fichiers : brands, regular, solid × eot, svg, ttf, woff, woff2) | 2 750 293 o | 2,7 Mio |
| `static/css_root/fontawesome.css` | 57 874 o | — |
| `static/css_root/all.min.css` | 59 119 o | — |
| Total Font Awesome | **2 867 286 o** (≈ 2,73 Mio) | — |
| `static/css_root/` entier | 276 695 o, dont `bootstrap.min.css` 159 702 o (**ce n'est pas du Font Awesome**) | 276 Kio |

Correction par rapport à une formulation courante : « 2,7 Mo `static/webfonts` + 276 Ko `static/css_root` » additionne 116 993 o de Font Awesome et 159 702 o de Bootstrap CSS.

État de chargement : aucune des trois bases (`base_app`, `base_acces`, `base_erreur`) ne charge Font Awesome (§2). **Mais** `accounts/templates/email-login/send-login.html:11-13` charge `css_root/bootstrap.min.css`, `css_root/all.min.css` et `css_root/fontawesome.css`, et `:15,33,34` `js_root/htmx.min.js`, `jquery.min.js`, `bootstrap.min.js`. Ce gabarit est rendu par `accounts.utility.function.send_email_login` (appelée par `accounts/views.py:67`) : c'est donc le dernier consommateur. La phrase « plus aucun gabarit actif ne le charge » est exacte pour les pages web, inexacte pour ce courriel. Utilité réelle de ces `<link>` dans un courriel : non vérifié.

Coût en service : ces fichiers sont copiés par `collectstatic` (poids du dépôt et de l'image), mais ne sont téléchargés par aucun visiteur de page. Proposition de gestion : `11_NON_REGRESSION.md`, section « Font Awesome : plan de retrait ». Rien n'a été supprimé.
