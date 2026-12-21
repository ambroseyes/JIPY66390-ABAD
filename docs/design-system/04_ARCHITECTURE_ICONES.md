# 04 — Architecture des icônes

Collection de référence : **Façades 2.0** (aplats pétrole `#004961`, jade `#00BE92`, turquoise `#007C70`, menthe `#AEF3DF`, accent doré `#FFB949` purement illustratif, grille 24).

## Source unique
`design/xxl-icons/icons.txt` (identifiant, libellé, tracé mono) + `design/xxl-icons/build.cjs` (illustrations en couleur, **associées par identifiant**) → `node build.cjs`, lancé depuis `design/xxl-icons/`, produit :
`static/xxl-icons/{clair,sombre,mono}/<id>.svg`, `static/xxl-icons/sprite.svg` (mono, `currentColor`), `catalogue.json`, `planche.svg`, `Galerie.html`.
Le générateur ne lit que `icons.txt`, `modele.html`, `marque.svg`, `architecture.png` et n'écrit que ces sorties ; aucune police, image embarquée dans un SVG, script ou ressource distante dans les SVG.

## Consommateurs
| Couche | Rôle |
|---|---|
| `static/xxl-icons/` | fichiers servis (clair/sombre : couleurs fixes ; mono + sprite : suit `color`) |
| `core/icones.py` | lit les tracés des SVG `mono` → `CATALOGUE` ; `ICONES` = catalogue + alias + `marque` ; `svg(nom, classe)` produit le `<svg class="icone">` en ligne (API historique, `{% icone %}`) |
| `core/templatetags/xxl_icons.py` | `{% xxl_icon "id" size=24 variant="mono" label="" %}` : valide id, variante, taille |
| `templates/components/xxl_icon.html` | rendu (sprite pour mono, `<img>` pour clair/sombre), accessibilité |
| `templates/xxl_icon.html` | compatibilité avec `{% include %}` du kit |
| `static/css/design-system/icons.css` | classes `.xxl-icon`, `.xxl-icon-label`, `.xxl-icon-container`, tailles `--xxl-icon-xs…xxl`, `prefers-reduced-motion` |

## Règles
- Mono + `currentColor` pour tout thème dynamique ; clair sur fond clair, sombre sur fond nuit, choisis explicitement.
- Sprite et fichiers servis par l'origine de l'application (pas de CDN).
- Icône adjacente à du texte : décorative (`aria-hidden`). Icône seule : `label=` ou nom accessible porté par le bouton. Jamais d'état par la couleur seule ; le doré n'a pas valeur de statut.
- Ajouter une icône : ligne dans `icons.txt` (identifiant français minuscule sans accent, à tirets), illustration dans `extra` de `build.cjs` (clé = identifiant), relancer le générateur, mettre à jour `NB_ICONES` du test.
