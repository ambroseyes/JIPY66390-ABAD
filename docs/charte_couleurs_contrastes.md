# Charte « Europe » : jetons de couleur et rapports de contraste

Source : charte XXL-Lockimmo « Europe » (palette p.6, contrastes p.7). Jetons : `static/css/serenity.css` (noms `--couleur-*` conservés ; valeurs de la charte). Rapports calculés selon WCAG 2.x (luminance relative sRGB) et gardés par `tests/test_design_tokens.py` et `tests/test_charte_contrastes.py`. Seuils : texte 4,5:1 (AA), composants 3:1 (1.4.11).

Règle de la charte : **le jade `#00BE92` ne porte jamais de texte blanc** (2,39:1, refusé). Il reste un jeton de décor (`--xxl-jade` : ruban de l'entrée de menu active). Texte sur jade : nuit `#062536` (6,62:1). Texte blanc : sur vert action `#006B54` (6,50:1). Menthe sur nuit : 8,91:1.

## Correspondance des jetons

| Jeton | Clair avant | Clair après | Sombre avant | Sombre après | Rôle |
|---|---|---|---|---|---|
| `primaire` | #14694A | #006B54 | #8BD5AC | #20DBAE | actions, liens, boutons (vert action) |
| `primaire-survol` | #0C5037 | #00523F | #A5E5C3 | #5CE8C5 | survol des actions |
| `fond` | #F7F9F8 | #EFF5F6 | #101915 | #062536 | fond de page (brume / nuit) |
| `surface` | #FFFFFF | #FFFFFF | #17231D | #163D4E | cartes, champs (blanc / surface nuit) |
| `surface-douce` | #F1F5F2 | #E3ECEE | #202F27 | #1E4A5E | surface teintée |
| `teinte` | #E5F3EB | #D6EDE7 | #213B2C | #0F4F5A | sélection, entrée de menu active |
| `texte` | #172520 | #062536 | #EEF5EF | #EFF5F6 | texte (nuit / brume) |
| `texte-secondaire` | #52635B | #476271 | #B0C4B6 | #B9CDD5 | texte secondaire (ardoise) |
| `discret` | #5B6C63 | #476271 | #9AB2A2 | #A5BDC7 | aides, métadonnées (ardoise) |
| `bordure` | #E1E8E3 | #D2DFE3 | #2C4034 | #2B5568 | séparateurs, bordure de carte (discrète) |
| `bordure-champ` | #7A8C82 | #6C8795 | #6F8C7B | #7E9DAB | contour de champ (≥ 3:1) |
| `accent` | #A24E2B | #004961 | #E58F68 | #20DBAE | accent textuel sûr (pétrole / menthe) |
| `succes` | #1F7A4D | #006B54 | #85CFA6 | #5EDDB0 | succès |
| `alerte` | #805719 | #865000 | #EDCB85 | #F2B55C | attention |
| `danger` | #A23439 | #AD2739 | #FFB1B3 | #FF9DA8 | erreur |
| `info` | #2F5D75 | #1758A0 | #8FC3DE | #94C2F2 | information |
| `focus` | #27885D | #004961 | #9DE3B9 | #20DBAE | anneau de focus |
| `desactive` | #8B918D | #8399A4 | #7A857F | #7E9DAB | état désactivé (exempté du contraste) |
| `entete` | #123E2D | #004961 | #0E2A1E | #04202F | en-tête (pétrole / nuit profonde) |
| `entete-survol` | #1E5A43 | #005F7E | #1A4130 | #0B3447 | survol de l'en-tête |
| `bandeau-fond` | #FFF3CD | #F6E7C9 | #3D3207 | #4A3208 | bandeau de démonstration |
| `bandeau-texte` | #533F03 | #3D2400 | #FBE9A8 | #FBE6B5 | texte du bandeau |

Jetons inchangés par la charte : `sur-primaire` (blanc en clair, nuit en sombre), `sur-danger`, `sur-entete` (blanc). Nouveaux jetons de décor (identiques à `static/xxl/palette.css`) : `--xxl-petrole #004961`, `--xxl-jade #00BE92`, `--xxl-nuit #062536`, `--xxl-menthe #20DBAE`, `--xxl-action #006B54`.

## Paires texte / fond (seuil 4,5:1)

| Paire | Clair | Sombre |
|---|---|---|
| `texte` sur `fond` | 14.38:1 | 14.38:1 |
| `texte` sur `surface` | 15.84:1 | 10.52:1 |
| `texte-secondaire` sur `fond` | 5.86:1 | 9.62:1 |
| `texte-secondaire` sur `surface` | 6.45:1 | 7.04:1 |
| `primaire` sur `fond` | 5.90:1 | 8.91:1 |
| `primaire` sur `surface` | 6.50:1 | 6.52:1 |
| `accent` sur `fond` | 8.97:1 | 8.91:1 |
| `accent` sur `surface` | 9.88:1 | 6.52:1 |
| `succes` sur `surface` | 6.50:1 | 6.87:1 |
| `alerte` sur `surface` | 6.64:1 | 6.37:1 |
| `danger` sur `surface` | 6.72:1 | 5.87:1 |
| `info` sur `surface` | 7.14:1 | 6.21:1 |
| `succes` sur `fond` | 5.90:1 | 9.39:1 |
| `alerte` sur `fond` | 6.03:1 | 8.70:1 |
| `danger` sur `fond` | 6.10:1 | 8.03:1 |
| `primaire-survol` sur `surface` | 9.22:1 | 7.62:1 |
| `primaire-survol` sur `fond` | 8.37:1 | 10.41:1 |
| `sur-primaire` sur `primaire` | 6.50:1 | 8.91:1 |
| `sur-primaire` sur `primaire-survol` | 9.22:1 | 10.41:1 |
| `sur-danger` sur `danger` | 6.72:1 | 8.03:1 |
| `sur-entete` sur `entete` | 9.88:1 | 16.76:1 |
| `sur-entete` sur `entete-survol` | 7.15:1 | 13.15:1 |
| `entete` sur `sur-entete` | 9.88:1 | 16.76:1 |
| `entete-survol` sur `sur-entete` | 7.15:1 | 13.15:1 |
| `bandeau-texte` sur `bandeau-fond` | 11.85:1 | 9.76:1 |
| `texte` sur `surface-douce` | 13.20:1 | 8.68:1 |
| `texte-secondaire` sur `surface-douce` | 5.38:1 | 5.81:1 |
| `discret` sur `surface` | 6.45:1 | 5.91:1 |
| `discret` sur `fond` | 5.86:1 | 8.07:1 |
| `discret` sur `surface-douce` | 5.38:1 | 4.87:1 |
| `primaire` sur `teinte` | 5.30:1 | 5.16:1 |
| `primaire` sur `surface-douce` | 5.42:1 | 5.37:1 |
| `info` sur `fond` | 6.48:1 | 8.49:1 |
| `info` sur `surface-douce` | 5.95:1 | 5.13:1 |
| `succes` sur `surface-douce` | 5.42:1 | 5.67:1 |
| `alerte` sur `surface-douce` | 5.54:1 | 5.25:1 |
| `danger` sur `surface-douce` | 5.60:1 | 4.84:1 |
| `danger` sur `teinte` | 5.48:1 | 4.65:1 |
| `info` sur `teinte` | 5.83:1 | 4.92:1 |
| `texte` sur `teinte` | 12.92:1 | 8.34:1 |
| `accent` sur `surface-douce` | 8.23:1 | 5.37:1 |

## Composants (seuil 3:1)

| Élément | Clair | Sombre |
|---|---|---|
| contour de champ sur `fond` | 3.44:1 | 5.51:1 |
| contour de champ sur `surface` | 3.79:1 | 4.03:1 |
| contour de champ sur `surface-douce` | 3.16:1 | 3.32:1 |
| anneau de focus sur `fond` | 8.97:1 | 8.91:1 |
| anneau de focus sur `surface` | 9.88:1 | 6.52:1 |
| anneau de focus sur `surface-douce` | 8.23:1 | 5.37:1 |
| anneau de focus sur `teinte` | 8.06:1 | 5.16:1 |
| anneau de focus (`sur-entete`) sur `entete` | 9.88:1 | 16.76:1 |
| bordure de carte sur `surface` (volontairement discrète) | 1.36:1 | 1.44:1 |

## Typographie

`--police: Inter, "Inter Repli", -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif` : Inter d'abord (variable latin 400–700, servie en local, `font-display: swap`, licence OFL), « Inter Repli » = Arial recalé sur les métriques d'Inter (évite le décalage de mise en page), Arial en secours. Graisses utilisées : 400, 500, 600, 650, 700 (toutes dans la plage variable). Corps 1 rem (16 px). Aucune police distante (test).

## Limites

Rendu visuel non vérifié dans un navigateur : seuls les rapports calculés et les tests de lecture des jetons garantissent l'accessibilité. Les couleurs hors charte (bandeau de démonstration) sont dérivées de `attention` et validées par calcul.
