# 01 — Audit iconographique

## 1. Constat principal

L'application n'utilise **qu'un seul système d'icônes** : 14 tracés SVG en ligne, fournis par `core/icones.py:8-23` et rendus par la balise `{% icone %}` (`core/templatetags/navigation.py:5-19`). Ils sont décoratifs (`aria-hidden`), colorés par `currentColor` (`static/css/serenity.css:198`), trait de 1,7, taille 1,25 rem (20 px). Le pictogramme de marque est déclaré **provisoire** (`core/icones.py:1-4`).

Tout le reste de l'interface (boutons, tableaux, états vides, messages, KPI, formulaires, pages d'erreur, pages d'accès) est **sans icône** : du texte seul, avec quelques glyphes Unicode ou pseudo-éléments CSS.

## 2. Bibliothèques : utilisées / non utilisées (preuves)

| Bibliothèque | Présente dans le dépôt | Réellement utilisée ? | Preuve |
|---|---|---|---|
| Font Awesome Free 5.15.4 | `static/css_root/fontawesome.css`, `all.min.css`, `static/webfonts/` (15 fichiers, 2,7 Mo) | **Non** | 0 classe `fa`/`fas`/`far`/`fab`/`fa-*` dans les gabarits, JS et Python ; `base_app.html:8-10`, `base_acces.html:9-11`, `base_erreur.html:8-9` ne chargent que `css/serenity.css` ; aucune référence à `css_root` ou `webfonts` hors tests et docs (`tests/test_feuilles_de_style.py:105`, `docs/UX_DESIGN_SYSTEM.md:286` qui le consigne déjà) |
| Bootstrap 4/5 (CSS+JS) | `static/css_root/bootstrap.min.css`, `static/js_root/bootstrap.min.js` | **Non chargé** | Même preuve. Seules traces : classes `alert alert-danger` dans `templates/code-messages/error.html` (gabarit hérité, inclus seulement par `templates/messages.html`, lui-même référencé uniquement par des tests) |
| Bootstrap Icons, Material Icons/Symbols | Aucune | Non | 0 occurrence (`bi bi-`, `material-icons`) |
| SVG en ligne (`<svg>`) | `core/icones.py:29` (unique générateur) | **Oui** | 0 `<svg` écrit à la main dans les 153 gabarits |
| `<img>` SVG/PNG | 5 balises dans `accounts/templates/accounts/reinitialisation-du-mot-de-passe.html:68,87,104,106,109` | **Non rendu** : gabarit sans vue (cité seulement par `tests/test_migration_comptes.py` et `tests/test_acces_l3.py`), chemins relatifs `img/…` | 8 fichiers SVG dupliqués : `annonces/static/img/` et `accounts/static/images/` (4 chacun) |
| Emojis | — | Non | Aucun caractère U+1F000–1FAFF |
| Glyphes Unicode décoratifs | CSS : `›` `▸` `▾` `⚠︎` `▲` `▼` ; gabarit : `→` | Oui, 6 lignes CSS + 1 gabarit (+ 2 puces d'impression) | voir inventaire §4 |

## 3. Constats utiles à l'intégration

1. **Composants centralisés = fort levier.** Un seul gabarit `templates/composants/etat_vide.html` sert 21 écrans ; `actions_formulaire.html`, `confirmation.html` (3 pages), `recherche_liste.html`, `en_tete_triable.html`, `messages_app.html` sont uniques. Modifier ces composants couvre l'essentiel sans toucher aux ~130 autres gabarits.
2. **Les statuts reposent sur la couleur et le texte** : `.message--success|info|warning|error` ne diffèrent que par `border-left-color` (`static/css/serenity.css:333-337`) ; les indicateurs du tableau de bord par la bordure (`serenity.css:449-451`). Une icône ajouterait un second canal (le kit demande « ne jamais exprimer un état par la couleur seule », README du kit).
3. **Thème clair/sombre** : la coque gère `color-scheme: light dark` (`templates/base_app.html:6`). Le sprite `mono` hérite de `currentColor` ; les variantes `clair`/`sombre` sont des `<img>` : elles ne changent pas toutes seules avec le thème (choix de variante à piloter, voir §6).
4. **Le sprite doit être servi de la même origine** (README du kit) : compatible, l'application sert déjà ses statiques depuis `static/`.
5. **Tests existants à adapter** quand `core/icones.py` changera : `tests/test_coque_v2.py:14,78,80,81,128` exigent `ICONES`, `<svg class="icone"` et `aria-hidden="true"`.
6. **Tailles** : actuelle 20 px (`serenity.css:198`), 18 px dans la recherche (`serenity.css:240`). Le kit recommande 24–40 px (modules), 20–24 px (actions), 16 px après contrôle en mono, zone tactile 44 px.

## 4. Écrans à traiter en priorité

| # | Cible | Fichier(s) | Raison | Gain |
|---|---|---|---|---|
| 1 | Barre latérale (6 groupes + 3 liens d'usage + marque + menu/fermer/réduire) | `core/navigation.py:30-41`, `core/templates/core/_menu_principal.html:3-21`, `core/icones.py` | Seul endroit déjà iconisé ; remplacement 1 pour 1, 14 identifiants | Cohérence immédiate |
| 2 | Tableau de bord : 9 indicateurs (KPI) | `annonces/templates/annonces/index.html:65-75`, `annonces/indicateurs.py:56-88` | Les KPI sont des tuiles de chiffres sans repère visuel ; niveau seulement par la couleur de bordure | Lecture rapide, second canal |
| 3 | Composant état vide (21 écrans) | `templates/composants/etat_vide.html` | Un fichier → 21 écrans ; sujet par écran déjà connu (titre) | Fort, coût faible |
| 4 | Boutons d'action transverses | `templates/composants/actions_formulaire.html`, `recherche_liste.html`, `confirmation.html`, `_barre_haute.html:4` | 105 boutons (`class="bouton`) dont ces composants sont la source principale ; verbes du kit : `valider`, `ajouter`, `modifier`, `supprimer`, `rechercher`, `telecharger` | Verbes homogènes |
| 5 | Accès rapides et état vide du tableau de bord | `annonces/templates/annonces/index.html:9-18, 114-123` | 6 boutons d'ajout + 3 boutons d'état vide | Découvrabilité |
| 6 | Hubs de module (cartes + chiffre) | `md_reg/templates/md_registre/hub.html:11-30`, `md_GED/templates/md_GD/hub.html:10-18` | Cartes titrées avec chiffre : emplacement naturel d'une icône 24–32 px | Repère de module |
| 7 | Messages et résumé d'erreurs | `templates/messages_app.html`, `templates/composants/resume_erreurs.html`, `serenity.css:333-337,364` | Statut par la couleur seule ; `⚠︎` en pseudo-élément (`serenity.css:364`) | Accessibilité |
| 8 | Pages d'erreur 400/402/403/403_csrf/404/500 | `templates/*.html` | Aucune illustration/icône | Moyen |
| 9 | Badges d'état | `core/templatetags/composants.py:121`, 10 gabarits les utilisent | Statut par texte+couleur | Moyen |
| 10 | Pseudo-éléments Unicode | `serenity.css:279,325,326,364,470,471` | À remplacer par `suivant`, `voir`, `retour`… ou à conserver (sémantique de tri, `aria-sort`) | Faible, optionnel |

## 5. Gabarits hérités (à ne pas iconiser tant qu'ils ne sont pas rendus)

`accounts/templates/accounts/reinitialisation-du-mot-de-passe.html`, `templates/code-messages/*.html` (4), `templates/error-pages/404_page.html` (0 référence), `templates/messages.html`, `media/moduleGED/travaux-de-xxl-immo.html` (fichier de contenu). Décision de l'équipe à prendre : suppression ou conservation.

## 6. Ce qui n'a pas pu être déterminé

- **Rendu réel** : aucune page n'a été exécutée (audit statique) ; les icônes éventuelles ajoutées par du JS dynamique n'existent pas : `static/js/*.js` (6 fichiers, 330 lignes) ne contient aucun SVG ni nom de classe d'icône (vérifié par `grep`), mais l'insertion de HTML par l'extérieur n'est pas exclue.
- **Gabarits e-mail** (`accounts/templates/registration/password_reset_email.html`, `email-login/send-login.html`, `md_extranet/templates/email/desinscrip_extra.html`) : lus uniquement par grep (aucune icône, aucune image) ; le rendu dans les clients de messagerie n'est pas vérifié. Les SVG ne sont pas fiables dans les e-mails : à ne pas iconiser sans test.
- **Gabarits d'impression** (`md_reg/.../impressions/mandat-gest.html`) non audités en détail (2 `•` repérés).
- **Variante sombre** : il n'a pas été vérifié comment `theme.js` bascule ; le choix `sombre` vs `mono` pour les tuiles de grande taille reste à décider (voir le constat 3).
- **Contenu du sprite** : conformité visuelle des 56 icônes non vérifiée ici (seule la liste du catalogue a été lue).
- **Écrans non couverts par un gabarit** : les URL de `md_travaux` pour demandes de devis (`urls.py` : `liste_demande_devis`, …) pointent vers `list_devis.html` / `list_ordre_serv.html` ; le lien exact vue↔gabarit n'a pas été tracé pour chaque cas.
