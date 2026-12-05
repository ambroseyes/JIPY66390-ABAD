# UX et design system : état réel et plan (UI-1, 2026-12-01)

Principe : **on étend l'existant, on ne crée pas un second frontend.** Le design system « Serenity » (`static/css/serenity.css`) et le gabarit `templates/base_app.html` restent la base de tous les écrans ; chaque écran reste fonctionnel pendant la refonte.

## 1. Ce qui est en place

### Jetons (`static/css/serenity.css`, bloc jusqu'à `/* FIN DES JETONS */`)
Couleurs (primaire, fond, surface, texte, texte secondaire, bordure, accent, succès, alerte, danger, info, focus), espacements (`--espace-1` à `--espace-6`), rayon, ombre, largeur de contenu, cible tactile minimale de 44 px. **Tests** (`tests/test_design_tokens.py`) : tous les jetons existent ; chaque couple texte/fond utilisé atteint le contraste WCAG AA (4,5:1 pour le texte, 3:1 pour le focus) ; **aucune couleur littérale hors du bloc des jetons**.

### Composants existants réutilisés
Boutons (`.bouton`, `--secondaire`, `--danger`), cartes (`.carte`, `--danger`), lignes d'action (`.ligne`), tableaux défilants (`.tableau-defilant`, `.tableau`), fil d'Ariane (`.fil`), listes simples, messages, formulaires (`champ_formulaire.html`), lien d'évitement, texte caché pour lecteurs d'écran.

### Composants ajoutés par UI-1
| Composant | Rôle | Garde-fous |
|---|---|---|
| Navigation par activités (`core/navigation.py`, balise `{% menu_principal %}`) | 6 groupes + 3 liens d'usage au lieu de 14 liens plats ; seconde barre pour les écrans du groupe actif | structure testée comme une donnée ; **test de dérive** : un écran qui utiliserait une clé de menu inconnue fait échouer la suite ; tout ancien écran reste atteignable |
| Recherche globale (`.recherche-globale`) | champ dans l'en-tête, vers l'écran de recherche de l'agence | libellé associé, rôle `search`, formulaire en GET |
| Seconde barre (`.sous-navigation`) | écrans du groupe courant, repère `aria-current` | cible tactile 44 px, contraste testé |
| Indicateurs (`.indicateurs`, `.indicateur`) | cartes-liens du tableau de bord, niveau par couleur de bordure | toute la carte est un lien ; nom accessible = valeur + libellé + détail |

### Responsive et accessibilité (vérifié par tests)
Fenêtre d'affichage déclarée ; un seul repère `main` ; lien d'évitement ; chaque repère de navigation a un libellé distinct ; liens avec texte ; cibles tactiles de 44 px sur les nouveaux composants ; règles pour les écrans étroits sur la recherche et les indicateurs ; animations coupées avec `prefers-reduced-motion` (existant). **Non vérifié** : lecteur d'écran réel, navigation au clavier de bout en bout dans un navigateur, zoom 200 %.

## 2. Navigation

| Groupe | Écrans |
|---|---|
| Tableau de bord | accueil |
| Location | mandats, baux, locataires, espace propriétaires |
| Travaux | travaux |
| Finance | prêts, comptabilité |
| Conformité et documents | conformité, documents |
| Analyse | recherche, qualité des données, recherches ciblées |
| Usage | mon compte, équipe (gérant seulement), aide |

**Compromis assumé** : un écran du groupe « Location » est à **deux clics** de l'accueil (groupe, puis écran) au lieu d'un. Si un accès direct est jugé important, la parade est une page d'entrée par groupe, non construite.

## 3. Tableau de bord : indicateurs calculés

Chaque indicateur est calculé sur les fiches de **l'agence** (jamais d'une autre), lit des `Decimal` exacts pour les montants, mène à un écran où agir, et ne coûte pas plus de requêtes quand les données grossissent (testé de 2 à 60 biens). Définitions verrouillées une à une dans `tests/test_tableau_de_bord.py` : biens suivis, baux en cours, baux à échéance (90 jours), loyers en retard (montant restant exact), loyers réglés ce mois-ci, sinistres ouverts, travaux en retard, anomalies de données de gravité haute, biens sans document.

**En cas de panne de lecture en base** (éprouvé par des fautes injectées, `tests/test_pannes_ui.py`) : l'aperçu chiffré est secondaire, donc l'accueil s'affiche quand même avec ses actions urgentes, un message visible « indicateurs momentanément indisponibles » et une erreur journalisée ; seule une erreur de base est absorbée, un défaut de programmation remonte (500). Le menu, indispensable à la page, donne la page d'erreur 500 du projet, sans détail technique. Non testé : une vraie coupure de PostgreSQL.

**Volontairement absents** : tâches et alertes de maintenance (aucun écran pour agir dessus : ce serait une information non actionnable). **Limite de lecture** : « loyers réglés ce mois-ci » compte les échéances dont le *dernier* règlement date de ce mois, pas chaque règlement partiel.

## 4. Pas encore fait (plan)

| Domaine demandé | État |
|---|---|
| Formulaires : validation en ligne, messages d'erreur homogènes | existant, **non refondu** |
| Tableaux : tri, filtres, pagination | **non fait** (tableaux défilants sans tri ni pagination) |
| Modales, notifications, états de chargement | **non faits** (aucune modale ni indicateur de chargement) |
| Icônes | **non faites** |
| Mode sombre | **non fait** |
| Refonte écran par écran (mandats, baux, travaux…) | **non faite** : seuls l'en-tête, la navigation et l'accueil changent |
| Pages d'entrée par groupe | **non faites** |
| Écran des tâches et tableau des alertes de maintenance (pour les ajouter au tableau de bord) | **non faits** (AUTO-2, MAINT-2) |

## 5. Phase B : migration des modules historiques vers `base_app.html`

| Module | Gabarits | Statut |
|---|---|---|
| Travaux | 4 + 1 partiel | **VERIFIED** (2026-12-04) : tests, captures 320 / 375 / 768 / 1024 / 1440 px. Pas DONE : ni lecteur d'écran réel, ni navigation clavier de bout en bout, ni vérification sur appareil. |
| Extranet | 5 + 2 partiels | **VERIFIED** (2026-12-04) : tests, captures 320 / 375 / 768 / 1024 / 1440 px. Pas DONE : mêmes limites que travaux. |
| Finance | 4 + 1 page vide | **VERIFIED** (2026-12-04) : tests, captures 320 / 375 / 768 / 1024 / 1440 px. Pas DONE : mêmes limites que travaux. |
| Comptabilité | 19 + 2 partiels | **VERIFIED** (2026-12-04) : tests de caractérisation écrits d'abord, puis migration ; captures 320 / 375 / 768 / 1024 / 1440 px. Pas DONE : mêmes limites que travaux. |
| Comptes (pages d'accès) | 9 + 4 partiels | **VERIFIED** (2026-12-04) : tests, captures 320 / 375 / 768 / 1024 / 1440 px (client anonyme). Identité « xi » conservée (décision du 2026-12-04). Pas DONE : mêmes limites que travaux. **Bloquant de mise en production : voir ci-dessous.** |

### Travaux : ce qui a changé
- `base_travaux.html` supprimée ; les 4 gabarits étendent `base_app.html` et la rubrique « Travaux » est repérée (`nav_actif`).
- Retirés : 3 liens trompeurs vers l'inscription Extranet (FN-2, UX-02), le « Welcome » anglais (UX-11), la colonne « N° » de la liste, `script.js` (il enlevait `required` avec jQuery : remplacé par `novalidate` sur le formulaire, comportement identique) et `style-travaux.css`.
- Ajoutés : fil d'Ariane, état vide explicatif, formulaire partagé `_formulaire_travaux.html` (ajout et modification), classes du design system sur les champs (`appliquer_les_styles`).
- Coque : à 320 px le bouton de recherche sortait de l'écran ; `min-width: 0` sur `.recherche-globale` dans la règle des écrans étroits.
- `list_ordre_serv.html` et `list_devis.html` (vides depuis 2022, jamais référencés) sont laissés en place : leur suppression n'est pas liée à la migration.

### Extranet : ce qui a changé
- `base_extranet.html` supprimée ; 5 gabarits migrés (accueil, liste, ajout, modification, inscriptions) ; la rubrique « Espace propriétaires » est repérée.
- Nouveau composant **navigation locale** (`.nav-locale`, partagé avec la seconde barre) : « Extranets » / « Inscriptions des propriétaires », libellée (`aria-label`) et l'écran courant repéré (`aria-current`). Elle remplace les liens « Home / Extranet / Inscrire une personne ».
- Formulaire commun `_formulaire_extranet.html` (logo : `multipart` conservé), classes du design system sur les champs, états vides explicatifs, bouton « Se désinscrire » nommé par le propriétaire (`aria-label`).
- Comportement conservé : le bouton « Ajouter » de la liste n'est proposé que lorsque l'agence n'a aucun extranet (comportement d'origine ; non imposé côté serveur : à confirmer). L'inscription reste indisponible (décision D5).
- Changement assumé : le formulaire passe en `novalidate` comme les autres formulaires Sérénité ; le serveur valide et signale chaque erreur (la validation du navigateur n'est plus utilisée).

### Finance : ce qui a changé
- `base_finance.html` et `md_finance.js` supprimés (le script ne servait que des éléments absents des pages finance). Les 5 pages (calculette, ajout/modification d'un prêt, ajout/modification d'une échéance) étendent `base_app.html` ; la rubrique « Prêts » est repérée.
- **Onglets du formulaire de prêt** (jQuery, `data-toggle="pill"`) remplacés par **deux sections visibles** : « Le prêt » et « Comptabilisation ». Une erreur de saisie n'est plus cachée dans un onglet inactif.
- **Page « Modifier une échéance »** : elle n'affichait qu'un titre, sans coque ni formulaire, alors que la vue l'enregistrait déjà et que la liste y renvoie par « Modifier ». C'est maintenant un vrai formulaire (même gabarit que l'ajout).
- Retiré : le « Hello landry » en dur (UX-11). Formulaires en `novalidate` (le serveur valide), classes du design system sur tous les champs.
- **Limite connue, traitée au lot G2** : la calculette (`Simuler un prêt`) affichait un formulaire dont le bouton « Calculer » ne calculait rien (la vue n'avait aucun traitement de POST). Elle calcule désormais.

### Comptabilité : ce qui a changé
- `base_cptable.html` et le script `md_cptable.js` supprimés (fichier vide, référencé avec un mauvais chemin : une erreur 404 à chaque page). 19 gabarits (accueil, 6 listes, 12 formulaires) étendent `base_app.html` ; la rubrique « Comptabilité » est repérée.
- **Navigation locale** (`.nav-locale`) : les 6 sections (classes, comptes, types, journaux, opérations diverses, APIs de paiement bancaire), libellée « Comptabilité : écrans », section courante repérée. Elle remplace la rangée de 7 liens Bootstrap (dont « Home »).
- Un formulaire partagé `_formulaire_cptable.html` pour les 6 ajouts et modifications ; classes du design system sur tous les champs ; états vides explicatifs.
- **Corrections de contenu** : en-têtes décalés des listes comptes et journaux (4 en-têtes pour 5 cellules) ; colonnes de la liste des APIs inversées (« Clé privé » affichait la clé publique) ; « None » affichés dans les opérations diverses remplacés par « — » ; le champ compte de l'opération diverse s'intitulait « Opération diverse ».
- La clé privée d'une API reste en écriture seule : jamais affichée (testé sur la liste, l'ajout et la modification).
- Les pages du grand livre (déjà sur Sérénité) n'affichent pas encore la navigation locale : à harmoniser.

### Comptes (pages d'accès) : ce qui a changé
- **Identité conservée** : bandeau vert, fond menthe, carte blanche, boutons verts et rouges (feuille `xxl-ancien.css`, tests de contraste inchangés). Seule la structure change.
- La base `base_accounts.html` ne charge plus qu'**une feuille** (au lieu d'environ 20), ni Bootstrap, ni jQuery, ni Font Awesome, ni ressource externe (plus de polices Google, de CDN ni de `@import` distant) ; elle a maintenant un `doctype`. Les icônes des réseaux sont des liens texte.
- Les **4 pages de mot de passe oublié** (exports Figma, autre identité) adoptent la carte de la connexion. Retirés : le faux numéro de support « 06 65 65 45 » et une faute de frappe (« exellence »).
- Un composant de champ partagé (`_champ_xi.html`, `_case_xi.html`) remplace des dizaines de blocs répétés : les 3 inscriptions passent de 408 à 121 lignes. L'astérisque « obligatoire » vient du CSS ; les étiquettes restent du texte simple.
- La fenêtre « Détails » du choix de compte est un `<dialog>` natif (Échap et bouton « Fermer »), avec un script sans bibliothèque.
- Messages et erreurs réutilisent le composant `message` de l'application.
- **Bloquant de mise en production** : le texte de la fenêtre « Détails » est un **« Lorem ipsum »** présenté comme « Conditions générales d'utilisation », identique pour les trois types de compte. Il a été repris tel quel (rien n'est inventé) : il faut fournir les vraies conditions générales.
- À décider : les 4 liens du pied de page pointent vers les pages d'accueil de Facebook, Twitter, LinkedIn et Instagram (pas vers les comptes de l'entreprise).
- Non traité (phase F) : les feuilles `accounts/static/css/*.css` (~11 600 lignes) ne sont plus chargées par ces pages mais restent sur le disque ; `reinitialisation-du-mot-de-passe.html`, `send-login.html` et la page d'atterrissage les utilisent peut-être encore.

### Garde-fous
`tests/ui_migration.py` (classes Bootstrap, styles en ligne), `tests/test_migration_comptes.py`, `tests/test_migration_cptable.py`, `tests/test_migration_finance.py`, `tests/test_migration_extranet.py` et `tests/test_migration_travaux.py` (aucune ressource historique chargée, un seul `main` et un seul `h1`, champs étiquetés et stylés, erreurs accessibles, suppression réservée au gérant).

### Limites connues, non traitées
- Les URL « demandes de devis » (`/demandes-devis/…`) réutilisent les vues des dossiers de travaux : mêmes écrans sous deux adresses. Décision métier à prendre.
- Le tableau garde 6 colonnes et défile horizontalement sur mobile ; une présentation en cartes relève de la phase E.

## 6. Phase C : bibliothèque de composants

Mesure du 2026-12-04 (après la phase B) : 5 partiels de formulaire presque identiques, 22 états vides copiés à la main, 66 fils d'Ariane écrits à la main, 28 tableaux dont 4 paginés, 46 boutons de soumission sans aucune protection.

| Composant | État | Où |
|---|---|---|
| Boutons (`.bouton`, `--secondaire`, `--danger`) | existant ; **chargement** (lot C1) ; **désactivé** (lot C5 : style prêt, aucun bouton désactivé n'existe encore dans l'application) ; bouton POST en forme de lien (`button.lien-seul`) | `static/css/serenity.css` |
| Verrou d'envoi et état de chargement | **VERIFIED** (lot C1) | `static/js/soumission.js`, chargé par `base_app.html` et `base_accounts.html` |
| Messages (`.message`) | existant | `templates/messages_app.html` |
| Navigation locale (`.nav-locale`) | **VERIFIED** (lot C3) : une balise et une donnée testable | `{% navigation_locale %}`, `core/navigation.py` (`NAVIGATIONS_LOCALES`) |
| Champ de formulaire | existant | `templates/champ_formulaire.html`, `champ_compte_saisie.html` |
| Formulaire (enveloppe, erreurs, actions) | **VERIFIED** (lot C2) : 1 composant, 5 partiels supprimés ; les formulaires multi-sections des modules locatif, GED, conformité et registre n'utilisent pas encore le composant | `templates/composants/formulaire.html` |
| État vide | **VERIFIED** (lot C2) : 1 composant, 20 copies converties | `templates/composants/etat_vide.html` |
| Fil d'Ariane | **VERIFIED** (lot C3) : une balise, 66 copies converties, `aria-current` sur la page courante | `{% fil_ariane %}`, `core/templatetags/composants.py` |
| Tableau | existant (défilant, légendé) ; **pagination : 17 listes sur 28** (lot C4a) ; **tri par colonne et recherche : 12 listes** (lot C4b) | `.tableau`, `core/pagination.py`, `core/listes.py`, `{% en_tete_triable %}`, `{% recherche_liste %}` |
| Fenêtre de dialogue | élément natif `<dialog>` seulement sur les pages d'accès ; aucun dans l'application | `accounts/` |
| Badge d'état | **VERIFIED** (lot C5) : une balise, un dictionnaire central, 8 affichages convertis | `{% badge_etat %}`, `core/etats.py` |
| Menus contextuels, panneaux latéraux, mode sombre | non faits | |

### Lot C1 : verrou d'envoi et état de chargement
- Tout formulaire `method="post"` ne part qu'**une fois à la fois** : un second envoi (double clic, réseau lent) est annulé. Le bouton reste **actif** (une éventuelle valeur est envoyée) et porte `aria-busy="true"` ; un message « Envoi en cours… » est annoncé aux lecteurs d'écran (`role="status"`).
- Désactivation par formulaire : attribut `data-sans-verrou`. Non verrouillés d'office : formulaires GET, `target` autre que `_self`, envoi déjà annulé par une validation.
- Le verrou est levé après 8 secondes (téléchargement, erreur réseau : la page ne change pas) et au retour dans la page (`pageshow`).
- L'indicateur est un cercle tournant, coupé par `prefers-reduced-motion`. Pas de baisse d'opacité : le contraste du texte du bouton ne change pas.
- **Vérification** : `tests/test_soumission.py` garde la structure ; le comportement se vérifie dans un navigateur avec `docs/ux/verification/soumission_banc_d_essai.html` (ouvrir le fichier, ou en ligne de commande : Chrome `--headless=new --virtual-time-budget=15000 --dump-dom <fichier>`). Résultat attendu dans le `<pre id="resultats">` : formulaire A `["parti","bloqué","parti"]`, bouton non désactivé, `aria-busy` posé puis retiré après 9 s ; B (opt-out), C (GET) et D (autre onglet) `["parti","parti"]` ; E (validation refusée) `["bloqué","bloqué"]` sans verrou posé.
- Limite : les tests automatiques ne lancent pas de navigateur (le CI distant n'a jamais démarré, D-GOV-5) ; la vérification du comportement reste manuelle.

### Lot C2 : formulaire et état vide en composants uniques
- **`composants/etat_vide.html`** : `titre` ; facultatifs `conseil`, `action_url` + `action_libelle`, `action2_url` + `action2_libelle` (bouton secondaire). Sans action : carte d'information seule. 20 copies converties (15 avec action, 5 informatives).
- **`composants/formulaire.html`** : `form`, `bouton` ; facultatifs `retour_url` (lien « Annuler »), `action`, `multipart`, `legende`, `corps_gabarit`. Il porte le bandeau d'erreurs, le CSRF, `novalidate`, la section par défaut (étiquettes reliées, deux colonnes) et les actions. `corps_gabarit` remplace la section par défaut quand un formulaire a plusieurs sections (le prêt : `md_finance/_corps_pret.html`). 21 formulaires convertis, 5 partiels supprimés.
- **Zéro changement visuel, prouvé** : `docs/ux/verification/rendu_pages.py` rend 56 pages (15 listes vides, une liste d'échéances vide et 40 pages de formulaire : ajout, modification, ajout refusé, modification refusée) en HTML normalisé. Lancé avant et après : `diff -r avant apres` est **vide**. Procédure : lancer le script sur un `git worktree` du commit de base, puis sur le commit à vérifier.
- **Régression attrapée par cette preuve** : mon premier commentaire d'en-tête du composant tenait sur plusieurs lignes ; Django ne reconnaît `{# … #}` que sur une seule ligne, le texte s'affichait donc dans les pages. Corrigé par `{% comment %}` et gardé par un test qui parcourt tous les gabarits.
- Limite : la preuve compare le HTML, pas le rendu dans un navigateur ; le CSS n'a pas changé.

### Lot C3 : fil d'Ariane et navigation locale
- **`{% fil_ariane %}`** (`{% load composants %}`) : le fil commence toujours par « Accueil » ; au plus **deux étapes** (`etape1`/`url1`/`arg1`, `etape2`/`url2`/`arg2`) ; le **corps** de la balise est la page courante (n'importe quel contenu, variables échappées). `urlN` est un nom d'URL (littéral ou variable), `argN` son argument unique facultatif. Un appel mal formé est refusé à la compilation du gabarit.

      {% fil_ariane etape1="Prêts" url1="list_prets" etape2="Échéances" url2="list_echeances" arg2=pret.pk %}Ajouter{% endfil_ariane %}

- **`{% navigation_locale "comptabilite" ecran="classes" %}`** : les écrans d'un module sont une **donnée** (`NAVIGATIONS_LOCALES` dans `core/navigation.py`, comme la navigation principale) ; des tests vérifient que chaque entrée pointe vers une route existante et que les clés sont distinctes. 2 partiels supprimés, 10 pages converties.
- **Preuve en deux temps** :
  1. *Zéro changement* : pour chacun des 66 fils, l'ancien bloc et le nouvel appel ont été rendus par Django avec le même contexte factice et comparés avant toute écriture (66/66 identiques) ; puis `docs/ux/verification/rendu_pages.py` (étendu à 79 pages : accueils de module, aide, graphe, confirmations de suppression, formulaires) donne un `diff -r` **vide** entre le commit de base et le commit converti.
  2. *Amélioration isolée* : `aria-current="page"` sur la page courante, ajouté en un seul endroit (le gabarit du composant) ; l'écart de rendu sur les 79 pages est **exactement** cet attribut (0 autre écart).
- Limites : au plus deux étapes intermédiaires (aucun fil existant n'en a davantage) ; un libellé mêlant texte et variable s'écrit `etape1="Texte "|add:variable` (3 cas) ; la navigation principale (`core/navigation.py`, `{% menu_principal %}`) est inchangée.

### Lot C4a : pagination des listes d'entités
- **13 listes** ne bornaient pas le nombre de lignes affichées : travaux, extranets, prêts, 6 listes comptables (classes, comptes, types, journaux, opérations diverses, APIs), classeurs, échéances de conformité, mandats et projets de mandat, propriétaires. Elles utilisent maintenant `core.pagination.paginer` (50 lignes par page, un numéro de page erroné n'est jamais une erreur) et le bloc `pagination.html` (affiché seulement au-delà d'une page).
- **Ordre explicite** : une pagination exige un ordre stable. Les listes sans ordre déclaré sont triées par `pk` (l'ordre d'insertion, donc celui que voyaient les utilisateurs) ; les listes déjà triées gardent leur tri avec `pk` en départage (`code`, `date_fin`, `name`).
- **Preuve** : `tests/test_pagination_listes.py` génère une classe de test par liste (chacune sur sa propre base) : une page de lignes puis le reste, aucune erreur sur `abc`/`0`/`-3`/`999`/vide, aucune ligne d'une autre agence affichée ni comptée, état vide conservé. Une liste de moins de 51 lignes est **identique à avant** : `docs/ux/verification/rendu_pages.py` (94 pages dont 15 listes remplies) donne un `diff -r` vide entre le commit de base et le commit modifié.
- `paginer` lit maintenant la taille de page à l'appel (et non à la définition), ce qui permet de la régler dans les tests.
- **Restent non paginées** : l'échéancier d'un prêt et les loyers d'un bail (une seule feuille par nature), les relevés, le rapprochement et le grand livre (bornés par une période), les résultats de la recherche transversale, les inscriptions de l'extranet. Le tri et les filtres restent à faire : parcourir une liste se fait pour l'instant avec « Page précédente / suivante ».

### Lot C4b : tri par colonne et recherche
- **Mécanisme commun** (`core/listes.py`) : une liste déclare une `ConfigurationListe` (colonnes triables : clé d'adresse → champ ; champs texte cherchés ; ordre par défaut). Adresse : `?tri=<clé>&sens=asc|desc&q=<texte>` (avec `?page=N`). **12 listes** : travaux, extranets, prêts, 6 listes comptables, mandats et projets, propriétaires, classeurs. Non fait : les échéances de conformité (liste Python triée selon un statut calculé) et les listes bornées par une période.
- **Balises** : `{% en_tete_triable "cle" "Libellé" %}` (en-tête `aria-sort` sur la colonne active, lien vers le sens opposé, indication « tri croissant/décroissant » pour les lecteurs d'écran, souligné en pointillé), `{% recherche_liste "Rechercher …" %}` (formulaire `role="search"` étiqueté, conserve le tri, bouton « Effacer la recherche » seulement pendant une recherche), `{% lien_page n %}` (les liens de pagination conservent la recherche et le tri). Le formulaire n'apparaît que s'il y a quelque chose à chercher ; une recherche sans résultat affiche « Aucun résultat pour … » et non l'état vide de première utilisation.
- **Sûreté** : seule une clé **déclarée** choisit le champ trié (jamais un nom venu de l'adresse : `tri=password` est ignoré) ; un sens autre que `desc` vaut `asc` ; le terme est borné à 100 caractères et cherché en `icontains` (Django échappe `%` et `_`) ; la recherche ne voit que les fiches de l'agence. **La clé privée bancaire n'est ni triable ni cherchable** (sa recherche permettrait de la deviner) : un test dédié le garantit, et une contre-épreuve qui l'ajoute aux champs cherchés fait échouer ce test. L'ordre se termine toujours par `pk` (pagination stable).
- **Preuve** : `tests/test_listes.py` (le mécanisme et les balises) et `tests/test_tri_recherche_listes.py` (une classe par liste : tri dans les deux sens, en-tête annoncé, clé ou sens inconnus ignorés, recherche, aucun résultat, aucune ligne d'une autre agence, formulaire seulement si utile, liens de pagination conservant les paramètres, terme de 5 000 caractères sans erreur). Le rendu de 94 pages ne diffère de la base que par le formulaire de recherche et les liens d'en-tête (0 autre écart). Les captures ont montré deux défauts que les tests ne voyaient pas (deux boutons « Effacer la recherche », en-têtes triables indiscernables) : corrigés.
- Limites : une seule colonne de tri à la fois ; la recherche porte sur une sous-chaîne (pas de mots séparés ni de tolérance aux fautes) ; les colonnes calculées (« État » des mandats) ne sont pas triables.

### Lot C5 : badge d'état, bouton désactivé
- **`{% badge_etat libelle %}`** (`{% load composants %}`) : le texte de l'état est **toujours** affiché ; le niveau (succès, attention, danger, info, neutre) ne choisit que le style : une pastille avec bordure, couleur par jeton. Niveau déclaré dans `core/etats.py` (`NIVEAU_DES_ETATS`, par libellé) ou imposé par `niveau="danger"` (ex. « 3 en retard ») ; un état inconnu est **neutre** (jamais deviné) ; un état vide affiche un tiret.
- **8 affichages convertis** (ils étaient en texte brut ou en gras) : échéances d'un prêt, nombre d'échéances en retard d'un prêt, baux, loyers, échéances de conformité (liste et détail), mandats (Expiré / En cours), dossiers de travaux (le **libellé** « En attente » remplace le code brut `en_attente`).
- **Garde-fous** : un test échoue si un état affichable par un modèle (loyers, baux, conformité, travaux) n'a pas de niveau déclaré ; un autre si un gabarit affiche de nouveau un état en texte brut ou en gras ; le contraste des cinq couleurs sur la surface est celui déjà testé par `test_design_tokens` (aucune couleur littérale).
- **Bouton désactivé** : `.bouton:disabled` et `.bouton[aria-disabled="true"]` (fond et bordure atténués par les jetons, `cursor: not-allowed`, pas d'opacité pour ne pas dégrader le contraste du texte). Aucun bouton désactivé n'existe aujourd'hui dans l'application : le style est prêt pour le premier besoin.
- **Bouton en forme de lien** : 4 boutons d'action de ligne (« Marquer comme faite », « Rouvrir », relances) s'affichaient en boutons natifs gris au milieu de liens ; `button.lien-seul` les aligne sur les autres actions (défaut vu sur capture, pas par les tests).
- **Fenêtre de dialogue : volontairement non faite.** Aucun besoin dans l'application : les confirmations de suppression sont des pages qui fonctionnent sans JavaScript et sont testées ; la seule fenêtre existante (pages d'accès, conditions générales) est un `<dialog>` natif déjà en place. Un composant générique sans usage serait spéculatif : à créer au premier vrai besoin.
- Limites : le dictionnaire est par **libellé** (un même libellé a le même niveau partout : « En retard » est toujours en danger) ; les relances (« Relance 1 : envoyée le … ») restent en texte ; les menus contextuels, panneaux latéraux et le mode sombre ne sont pas faits.

### Lots suivants (proposés)
- **C6** : à décider selon les besoins (mode sombre, panneau latéral de détail, extension de la recherche aux échéances de conformité).

## 7. Phase D : tableau de bord par rôle

### Audit (2026-12-05)
- Le tableau de bord (`annonces/home.py`, `annonces/templates/annonces/index.html`) repose déjà sur des données réelles et ne change pas de logique métier. Mais il **ignorait le rôle** : gérant, collaborateur et lecture seule voyaient la même page.
- À l'état vide, il proposait « Ajouter un mandat », « Créer un dossier de travaux », « Ajouter des documents » **y compris à un profil lecture seule**, dont le serveur refuserait l'enregistrement.
- À l'état rempli, il n'y avait **aucun accès rapide**.
- Sur mobile, la phrase « Voici ce qui nécessite votre attention » était suivie de 9 cartes d'indicateurs : « Action requise » n'apparaissait qu'après ~1 450 px de défilement.

### Les trois profils (permissions réelles, `core/catalogue.py`)
| | Gérant | Collaborateur | Lecture seule |
|---|---|---|---|
| Lire les données de l'agence | oui | oui | oui |
| Créer et modifier | oui | oui | **non** |
| Supprimer, gérer l'équipe, régler l'autonomie, clôturer | oui | non | non |

### Lot D1 : ce qui a changé
- **Profil calculé sur les permissions, pas sur le nom du rôle** : `core.autorisation.role_et_permissions(user)` lit le rôle et ses permissions en une fois (même refus par défaut que `peut`, qui reste la référence ; un test vérifie qu'elles répondent pareil pour chaque rôle et chaque permission du catalogue). Elle réutilise la relation `user.membre` déjà chargée pendant la requête : la page d'accueil reste à 3 recherches d'appartenance, limite fixée par `test_the_home_page_does_not_repeat_the_membership_lookup`.
- **Lecture seule** : une note explicite (« Vous avez un accès en lecture seule : vous pouvez tout consulter, mais ni créer ni modifier ») ; aucune invitation à créer ; à l'état vide, un texte honnête (« Votre agence n'a encore rien enregistré… ») au lieu de boutons qui mèneraient à un refus.
- **Gérant et collaborateur** : une section **« Accès rapides »** (ajouter un mandat, un locataire, un document ; créer un dossier de travaux ; ajouter une échéance de conformité) ; le **gérant seul** y trouve « Gérer l'équipe ».
- **Hiérarchie** : « Action requise » et « À préparer » viennent **avant** « Vue d'ensemble », de sorte que les priorités ne soient jamais sous la ligne de flottaison (ordre : priorités, vue d'ensemble, documents récents, accès rapides).
- **Inchangé** : les alertes et les indicateurs sont identiques pour les trois rôles (le rôle ne cache aucune donnée consultable) ; aucun nouvel indicateur n'a été ajouté.
- **Choix assumé** : les accès rapides sont un ensemble **fixe** (les mêmes actions que l'état vide propose). Aucune donnée d'usage ne permet de dire quelles actions sont « fréquentes » ; je ne l'invente pas.

### Lot D2 : « Ajouter » seulement pour qui peut enregistrer
- **Indicateur `peut_ecrire`** (`core.context_processors.droits_d_ecriture`, déclaré dans `src/settings.py`) disponible dans tous les gabarits, comme `peut_supprimer`. Il lit `user.membre`, déjà chargé par la requête : aucune recherche de plus. Compte inactif, anonyme ou sans agence : faux. Il lit le catalogue (`core.catalogue.permissions_du_role_systeme`) et non la base ; un test vérifie que le catalogue et les rôles stockés disent la même chose. **Présentation seulement** : le serveur refuse l'écriture quoi qu'affiche la page (`core.autorisation.peut`).
- **Masqué pour la lecture seule** : les boutons « Ajouter … » de 17 pages de liste (mandats, propriétaires, baux, locataires, loyers, prêts, échéances, documents, classeurs, comptabilité, travaux) et des accueils de module (documents, registre, travaux), « Modifier le prêt », « Ajouter les mois manquants », « Enregistrer un règlement », « Transformer en mandat » et les liens d'écriture de la page d'aide.
- **État vide** (`composants/etat_vide.html`) : sans `peut_ecrire`, le conseil et les actions disparaissent au profit d'un constat neutre (« Rien n'a encore été enregistré ici par l'équipe. »). Refus par défaut : un gabarit qui n'a pas le droit dans son contexte n'affiche aucune action.
- **Preuve par parcours** (`ParcoursSelonLeDroitTests`) : un compte lecture seule suit tous les liens du site à partir de l'accueil ; aucune page autre qu'un formulaire ne lui propose un lien d'ajout, d'inscription de règlement ou de transformation. Un second test vérifie que le même parcours en voit bien plus de 20 pour un gérant et un collaborateur (sinon « aucun lien » ne prouverait rien). Ce parcours a trouvé deux oublis de ma première passe (page d'aide, « Transformer en mandat »).

### Ce que D2 laisse volontairement
- Les liens **« Détail » / « Modifier »** des lignes restent visibles en lecture seule : le formulaire sert aussi de fiche de consultation, et il n'existe pas d'écran de détail distinct. L'enregistrement y reste refusé par le serveur. Les masquer retirerait la consultation. Une vraie vue de lecture est un chantier à part.
- Les pages de formulaire atteintes par ces liens affichaient encore leur bouton « Enregistrer » à un profil lecture seule : traité au lot D3.
- Les liens « Détail de l'échéance » (conformité), relances et propriétaires n'ont pas été revus un à un au-delà du parcours.

### Lot D3 : formulaires et actions de ligne en lecture seule
- **Pages de saisie** (composant `composants/formulaire.html` et 8 gabarits directs : échéance de conformité, document, classeur, bail, locataire, règlement, propriétaire, mandat/projet) : sans `peut_ecrire`, le bouton « Enregistrer » disparaît, une note « Vous consultez cette fiche en lecture seule : l'enregistrement est désactivé » (`composants/lecture_seule.html`) s'affiche, et le lien de retour reste. Les champs restent lisibles : le formulaire continue de servir de fiche de consultation.
- **Actions de ligne et de page** masquées : « Marquer comme faite » / « Rouvrir » (échéances), « Préparer » / « J'ai relu » (relances), « Enregistrer le texte », « Marquer comme envoyée », « Envoyer par e-mail », « Détacher la règle », « Calculer avec cette règle », « Ajouter une pièce », « Se désinscrire » (extranet).
- **Preuve par parcours** (`FormulairesSelonLeDroitTests`) : un compte lecture seule suit tous les liens depuis l'accueil ; aucune page ne lui propose un formulaire POST soumettable hors compte personnel (déconnexion, mot de passe, profil) ; chaque page de saisie qu'il atteint porte la note. Le même parcours en trouve plus de 20 pour gérant et collaborateur. Le jeu de démonstration ne contenant pas d'échéance de conformité, le test en sème une (avec sa pièce) : sans elle, une contre-épreuve sur ces pages passait inaperçue.
- **Limites** : le parcours ignore les pages qui ne répondent pas 200 (couvertes par `test_liens_sans_refus`). Les confirmations de suppression ne sont atteintes que par les liens du gérant. La page « Mon compte » (profil, mot de passe) est volontairement exclue : elle est personnelle, pas un droit sur les données de l'agence.

### Limites
- Pas de tendances ni de graphiques : les indicateurs sont calculés à la demande sur l'état courant (`annonces/indicateurs.py`) et leur historique n'est pas conservé ; une évolution dans le temps n'aurait donc pas de source (aucun indicateur n'est ajouté sans source, méthode de calcul, périmètre et utilité métier). Non vérifié : si l'historique des événements d'audit pourrait en tenir lieu.
- Les tâches du moteur d'autonomie et les alertes de maintenance restent absentes (aucun écran pour agir dessus).
- Le tableau de bord n'est pas encore personnalisé par **responsabilité** (par exemple « mes dossiers ») : les fiches portent leur créateur (`user`), pas un responsable assigné, et le périmètre de lecture est celui de toute l'agence ; filtrer sur « mes fiches » serait possible mais n'a pas été demandé ni défini.

## 8. Phase E : mobile et mode sombre

### Lot E1 : mode sombre
- **Mécanisme** : la charte est déjà pilotée par des jetons ; le mode sombre redéfinit ces jetons dans un bloc `@media (prefers-color-scheme: dark)` de `static/css/serenity.css`, sans aucune règle ailleurs. Il suit la préférence de l'appareil (aucun interrupteur manuel ni stockage). `color-scheme: light dark` et `<meta name="color-scheme">` font suivre les contrôles natifs (champs, cases, sélecteurs de date, barres de défilement) et évitent un flash blanc au chargement.
- **Nouveaux jetons** : texte posé sur un fond de marque (`sur-primaire`, `sur-danger`, `sur-entete`), fond d'en-tête (`entete`, `entete-survol`) et bandeau de démonstration (`bandeau-fond`, `bandeau-texte`). Le texte blanc sur les boutons ne convient plus quand la couleur de marque s'éclaircit : en mode sombre, le bouton plein est vert clair avec texte foncé. `--couleur-blanc`, devenu inutile, est supprimé.
- **Mode clair inchangé** : les jetons clairs gardent leurs valeurs (un test le vérifie pour les boutons et l'en-tête). Deux écarts assumés : le bandeau de démonstration passe d'un style en ligne à une classe (mêmes couleurs), et le survol du bouton de recherche de l'en-tête s'assombrit de 8 % au lieu de passer à la couleur de surface.
- **Contrastes testés dans les deux palettes** (`tests/test_design_tokens.py`) : texte, texte secondaire, liens, statuts, boutons, en-tête, bandeau (4,5:1) ; anneau de focus sur fond, surface et en-tête, contour des champs (3:1).
- **Périmètre** : toutes les pages de l'application (`base_app.html`, `base_erreur.html`). Les pages d'accès (connexion, inscription, mot de passe) gardent leur identité « xi » et leurs propres feuilles de style : elles restent claires. Les feuilles héritées (`annonces/static/css/*.css`, `accounts/static/css/*.css`) contiennent des centaines de couleurs en dur : leur nettoyage est la phase F.
- **Vérification visuelle** : accueil, liste, formulaire et liste de prêts, en clair et en sombre, à 375 et 1 024 px. L'émulation de la préférence par Chrome en ligne de commande n'ayant pas fonctionné, les captures « sombres » utilisent une copie du CSS où le bloc sombre s'applique sans condition : même cascade, mais ce n'est pas la préférence réelle d'un appareil. À confirmer sur un appareil en mode sombre.
- **Non vérifié** : le contraste de pixels réellement rendus (seuls les jetons sont mesurés), le lecteur d'écran, et les pages d'impression.

### Lot E2 : petits écrans
Mesuré avant de corriger, dans un vrai navigateur, sur 95 motifs de page (une page par motif d'adresse, gérant, base de démonstration) à 320, 375 et 768 px : `docs/ux/verification/mesure_mobile.py` (code de sortie 1 si une page défile horizontalement).

| | avant | après |
|---|---|---|
| Pages qui défilent horizontalement, 320 px | 14 | 0 |
| idem, 375 px | 9 | 0 |
| idem, 768 px | 1 | 0 |
| Cibles tactiles de moins de 44 px, 375 px | 5 pages touchées | 0 |
| Hauteur de l'en-tête à 375 px | 5 lignes (~310 px) | 2 lignes (~110 px) |

- **Cause principale du défilement horizontal** : le texte caché des en-têtes triables (`.visuellement-cache`, `position: absolute`) n'est pas rogné par `overflow-x: auto` du tableau, car son bloc conteneur est la page. Il élargissait la page de la largeur du tableau (777 px de contenu à 375 px). Correctif : `.tableau-defilant` est positionné (`position: relative`), il devient le bloc conteneur et rogne ce texte. Ce défaut ne se voyait pas dans mes premières mesures, qui ignoraient les éléments situés dans un conteneur à défilement.
- **Pages de confirmation de suppression** : la liste `.resume` (`max-content 1fr`) débordait avec un libellé long ; une colonne `minmax(0, 1fr)`, retour à la ligne des mots longs et une seule colonne sur petit écran.
- **En-tête compact** : marque et navigation sur une seule ligne défilante, recherche pleine largeur dessous ; même défilement pour la seconde barre et la navigation locale. `static/js/navigation.js` amène l'entrée courante (`aria-current`) dans la vue ; sans lui la navigation défile à la main. Aucune lecture ni écriture hors de la page.
- **Cibles tactiles** : liens de tri (18 px de haut), lien d'évitement (41 px), sélecteur de rôle et champ d'invitation de la page équipe, champs de période du grand livre et du relevé des règlements, champ de recherche du graphe : tous à 44 px.
- **Gardes dans la suite de tests** (`tests/test_mobile.py`) : elles vérifient la présence des règles qui corrigent ces causes ; elles ne remplacent pas la mesure en navigateur.
- **Limites** : mesure faite dans une iframe de la largeur voulue avec Chrome, pas sur un appareil ; la navigation défilante masque les entrées éloignées tant qu'on ne défile pas (la première ligne en montre environ deux) ; le fil d'Ariane passe à la ligne sur deux rangées de 44 px ; le défilement horizontal propre à un tableau large reste (c'est le comportement voulu, signalé par la coupe de la colonne) ; pas d'essai au clavier ni au lecteur d'écran du défilement de la navigation.

## 9. Phase F : nettoyage

### Lot F1 : feuilles de style orphelines et styles en ligne
- **Inventaire** : 62 feuilles CSS ; **37 n'étaient référencées par rien** (ni gabarit, ni script, ni autre feuille, ni test) : 447 Ko, toutes suivies par git, essentiellement des exports de maquettes (« creation-de-compte-entreprise », « registre-de-mandat », « wrapper-mandat-list-filter », bibliothèque `slick` dupliquée…). Elles sont supprimées.
- **Preuve de non-régression** : `docs/ux/verification/rendu_pages.py` avant et après sur 94 pages : **HTML rendu identique** ; `collectstatic` passe ; suite complète verte.
- **Garde** (`tests/test_feuilles_de_style.py`) : un test échoue dès qu'une feuille de style n'est plus référencée (vérifié en en créant une). Le balayage lui-même est contrôlé (il doit voir `serenity.css`, référencée par les deux gabarits de base).
- **Styles en ligne** : les trois derniers `style=` des pages de l'application (marges, retours à la ligne conservés) deviennent des classes utilitaires par jetons (`.marge-haut-3`, `.marge-haut-4`, `.texte-preserve`) ; un test interdit tout `style=` dans un gabarit qui étend `base_app.html`.

### Constats laissés tels quels (décisions à prendre, rien de supprimé)
- **`templates/pages/landing-page.html`** (aucune route, dernière modification en 2022) : supprimée au lot F2, voir ci-dessous.
- **Collisions de noms** : `css/globals.css` et `css/styleguide.css` existent en trois exemplaires (comptes, annonces, registre), `css/mobile.css` en deux. Django ne sert que le premier trouvé selon l'ordre des applications ; les autres sont masqués. Non vérifié : si les copies sont identiques.
- **Images et polices** : 447 des 479 fichiers statiques (images, polices) ne sont référencés nulle part dans le dépôt (~8,5 Mo). Je n'y ai pas touché : un fichier peut être appelé par une adresse absolue (e-mails, contenu externe) que ce balayage ne voit pas.
- **Pages d'accès et comptes** : `base_accounts.html` (feuille `xxl-ancien.css`) et la réinitialisation du mot de passe gardent leurs feuilles héritées avec leurs couleurs en dur : ces pages gardent volontairement leur identité et restent claires (décision de la phase B).
- **Gabarits `code-messages/*`** : `style=` en ligne et classes Bootstrap, utilisés par les pages d'accès uniquement.

### Lot F2 : page d'accueil publique abandonnée
- **Supprimé** : `templates/pages/landing-page.html` (rendue par aucune route, citée seulement dans la documentation et en commentaire de deux feuilles ; dernière modification en 2022) et les **10 feuilles de style que seule elle chargeait** (607 Ko : connexion, création de compte, pop-ups des conditions générales, mot de passe oublié, `mobile.css` des comptes et des annonces). Les 7 autres feuilles qu'elle chargeait restent : un autre gabarit les référence (réinitialisation du mot de passe, e-mail de connexion).
- **Méthode** : le gabarit est supprimé d'abord ; le test des feuilles orphelines devient rouge et désigne exactement les 10 feuilles à retirer, puis redevient vert.
- **Preuve** : HTML rendu de 94 pages **identique** à celui du commit F1 (référence reconstruite dans un `git worktree` du commit précédent) ; `collectstatic` passe ; suite complète verte.
- **Réversible** : tout est dans l'historique git (dernier commit avant suppression : voir `git log -- templates/pages/landing-page.html`).
- **Restes signalés** : traités au lot F3.

### Lot F3 : fichiers statiques morts
Avant : 511 fichiers statiques (CSS, scripts, images, polices), 14,4 Mo dans les dossiers `static`. Après : environ 50 fichiers, 3,6 Mo. 469 fichiers supprimés, tous suivis par git donc récupérables.
- **212 copies masquées (4,5 Mo)** : quand deux applications portent le même chemin (`css/globals.css`, `css/styleguide.css`, `img/…`), Django ne sert que la première (ordre : `static/`, comptes, annonces, registre) ; `collectstatic` aussi. Les autres n'étaient jamais servies. 207 étaient identiques à la copie servie ; 5 différaient (`globals.css` et `styleguide.css` du registre et des annonces, `script.js`), sans conséquence puisqu'elles ne sont pas servies.
- **251 images et polices (4,35 Mo) et 7 scripts sans référence** : ni gabarit, ni script, ni feuille ne les cite (au nom pour les images, au chemin servi pour les scripts : `js/jquery.min.js` n'est pas `js_root/jquery.min.js`). Recherche de références construites dynamiquement (`{% static %}` avec variable, chemins `img/` concaténés) : aucune.
- **Une référence cassée trouvée par le garde** : le gabarit d'e-mail de connexion déclarait une image `og:image` (`favicon2.ico`) qui n'existe nulle part ; la balise est retirée (sans effet utile dans un e-mail).
- **Gardes** (`tests/test_feuilles_de_style.py`) : aucune copie masquée ; aucun script, image ni police sans référence ; tout `{% static 'x' %}` littéral des gabarits et tout `url()` local des feuilles servies pointent vers un fichier existant. Chacun est vérifié par mutation (image orpheline, copie masquée, référence cassée). La détection d'une référence exige une frontière de mot (`e.style.css` dans jQuery n'est pas `style.css`), ce qui a révélé une dernière feuille morte (`md_reg/static/css/style.css`).
- **Preuves** : HTML rendu de 94 pages identique à F2 ; `collectstatic` passe ; mesure mobile inchangée (0 page qui défile, 0 cible trop petite) ; suite complète verte.
- **Limites** : un fichier appelé par une adresse absolue hors dépôt (e-mail déjà envoyé, site tiers, contenu en base) ne se voit pas ; le recours est l'historique git. Les sources de la bibliothèque `slick` (`.less`, `.scss`, `config.rb`) ne sont pas des extensions contrôlées et restent. Une image référencée seulement par un nom très courant dans un autre fichier peut échapper à la détection (faux négatif prudent, jamais une suppression à tort).

## 10. Bilan des phases B à F

### Ce qui a été fait (une PR par lot, empilées)
| Phase | Contenu | PR |
|---|---|---|
| B | Migration vers la charte « Sérénité » de 5 modules : travaux, extranet, finance, comptabilité, comptes | #40 à #44 |
| C | Composants communs : état vide, formulaire, fil d'Ariane, tableaux triables et recherche, pagination, badges d'état, verrou de double envoi | #45, #46, #48, #50, #51, #52 |
| D | Tableau de bord selon le rôle ; actions d'écriture masquées à la lecture seule (listes, formulaires, actions de ligne) | #54, #56, #57 |
| E | Mode sombre par les jetons ; petits écrans (défilement horizontal, en-tête, cibles de 44 px) | #58 |
| F | Suppression des feuilles de style, scripts, images et polices morts ; fin des `style=` dans les pages de l'application | #60, #61, #62 |

À la date du bilan, les phases B à D sont fusionnées dans `master` ; E et F restent une pile de PR ouvertes (#58 → #60 → #61 → #62). Comme pour les lots précédents, la pile se fusionne du bas vers le haut, puis la dernière branche dans `master` : fusionner #58 dans sa base seule (une branche déjà fusionnée) n'enverrait rien dans `master`.

### Ce qui est prouvé, et comment
- **Suite de tests** : 2 537 tests verts (19 ignorés) à la fin de la phase F.
- **Rendu** : comparaison du HTML normalisé avant/après (`docs/ux/verification/rendu_pages.py`) sur 94 pages à chaque refactoring de gabarits.
- **Petits écrans** : mesure en navigateur de 95 motifs de page à 320, 375 et 768 px (`mesure_mobile.py`) : 0 page qui défile horizontalement, 0 cible de moins de 44 px.
- **Contrastes** : jetons clairs et sombres testés (texte 4,5:1 ; focus et contours 3:1).
- **Droits** : un compte lecture seule suit tous les liens du site ; aucune page ne lui propose un ajout ni un formulaire soumettable hors compte personnel.
- **Fichiers statiques** : aucun fichier mort ni copie masquée, aucune référence `static` cassée (gardes dans la suite).
- **Contre-épreuves** : chaque garde a été vérifiée par mutation (on casse, le test doit échouer).

### Ce qui n'est pas vérifié
- **Appareil réel** : toutes les mesures et captures viennent de Chrome en ligne de commande, dans une iframe de la largeur voulue. Le mode sombre n'a pas été vu sur un téléphone ; les captures « sombres » utilisent une copie du CSS où le bloc sombre s'applique sans condition.
- **Accessibilité** : pas d'essai au clavier ni au lecteur d'écran, en particulier sur la navigation à une ligne défilante ; le contraste est mesuré sur les jetons, pas sur les pixels rendus.
- **Impression** et **références externes** aux fichiers statiques supprimés (adresse absolue, e-mail déjà envoyé) : non couvertes.

### Décisions et défauts restants (signalés, non traités)
- **Texte des conditions générales** : encore du faux texte (lorem ipsum) ; un texte réel est à fournir avant toute mise en production.
- **Mode sombre** : suit seulement la préférence de l'appareil, sans interrupteur.
- **Pages d'accès** (connexion, inscription, mot de passe) : identité « xi » et feuilles propres conservées, donc toujours claires, avec des couleurs en dur.
- **Fil d'Ariane** sur petit écran : passe à la ligne sur deux rangées de 44 px.

## 11. Défauts repris après le bilan

### Lot G1 : liste de conformité triable et code mort des vues de travaux
- **Liste des échéances de conformité** (`md_conformite`) : tri par intitulé, échéance et nombre de pièces ; recherche dans l'intitulé et les notes ; mêmes composants et même contrat que les autres listes (`ConfigurationListe`, état dans l'adresse, pagination qui conserve tri et recherche). Elle est ajoutée au jeu de tests généré (10 tests par liste) et complétée de tests propres.
- **Ordre par défaut conservé** : sans tri choisi, les échéances ouvertes d'abord (la plus proche en tête), puis les faites (la plus récente en tête). Avec un tri, l'ordre demandé s'applique à toutes.
- **Colonnes non triables, volontairement** : le statut affiché (« en retard » dépend de la date du jour, il n'existe pas en base) et la date de réalisation (vide pour les échéances ouvertes : la place des valeurs absentes varie selon la base de données). Une clé non déclarée est ignorée sans erreur.
- **Isolation** : la recherche et le tri ne portent que sur les échéances de l'agence (testé avec une échéance d'une autre agence).
- **Code mort supprimé** : les quatre classes `*DemandeDevis` de `md_travaux/views.py` (113 lignes) ; les routes `demandes-devis/*` pointent déjà sur les vues du dossier de travaux. Un test (`test_vues_atteignables`) échoue si une classe de vue de ce module n'est plus atteinte par une route ; il ne couvre pas les autres modules.
- **Vérifié** : contre-épreuves (ordre par défaut ignoré, notes retirées de la recherche, colonne non déclarée, recherche hors agence) toutes détectées ; mesure mobile inchangée (0 page qui défile, 0 cible trop petite) ; suite complète verte.

### Lot G2 : la simulation de prêt calcule
La page « Simuler un prêt » affichait un formulaire dont la vue ne traitait aucune soumission : « Calculer » rechargeait un formulaire vide. Le bilan la laissait ouverte comme décision produit (« l'implémenter ou retirer le bouton ») ; **j'ai choisi de l'implémenter**, avec des hypothèses standard, affichées avec le résultat. Si le produit ne veut pas d'un simulateur, la solution est de retirer la page : tout est isolé dans `md_finance/simulation.py`, la vue, le formulaire et un gabarit.
- **Calcul** (`md_finance/simulation.py`, pur : aucune lecture ni écriture en base) : prêt à taux fixe, **mensualités constantes** ; taux mensuel = taux annuel ÷ 12 ; mensualité = P·r / (1 − (1 + r)^−n) (P/n si le taux est nul), arrondie au centime ; intérêts du mois = capital restant dû × r, arrondis au centime ; la dernière mensualité solde le capital et absorbe les arrondis (l'écart avec la mensualité constante est d'au plus un centime par mois), si bien que le capital remboursé vaut exactement le montant emprunté. Dates : le jour de la première échéance est conservé, ramené en fin de mois si besoin (31 janvier, 28 ou 29 février, 31 mars). Hors assurance, frais de dossier et garantie : **ce n'est ni un TAEG ni une offre de prêt**, et la page le dit.
- **Bornes** : montant strictement positif (10 chiffres, 2 décimales au plus), taux de 0 à 100 % (3 décimales au plus), durée de 1 à 600 mois, dernière échéance avant l'an 2200. Les messages d'erreur ne reprennent jamais la valeur saisie. Les lecteurs de valeurs existants (`core/lecture_valeurs.py`) sont réutilisés : virgule décimale, espaces de milliers, « € » et « % » acceptés.
- **Soumission en GET** : la simulation ne modifie rien ; en GET, elle reste ouverte aux membres en lecture seule (le serveur refuse tout POST à ce rôle) et l'adresse est partageable. Contrepartie : montant, taux et durée figurent dans l'adresse (journaux d'accès) ; ce ne sont pas des données personnelles.
- **Composant de formulaire** : nouveau paramètre `methode` (« get » : pas de jeton CSRF, bouton toujours visible, pas de note de lecture seule). Les erreurs portant sur l'ensemble du formulaire s'affichent désormais dans la section par défaut. Les trois tests de migration qui supposaient un formulaire POST pour la calculette ont été adaptés (pas de jeton attendu pour un GET) ; les autres pages rendues sont identiques (comparaison du HTML sur 94 pages, à la date près).
- **Résultat** : mensualité, nombre de mensualités, total des intérêts, coût total, et tableau d'amortissement dans un bloc repliable (la ligne de résumé est stylée comme un lien, avec un repère ouvert/fermé).
- **Vérifié** : valeurs de référence recalculées indépendamment en virgule flottante (200 000 € à 3 % sur 240 mois : 1 109,20 € ; 100 000 € à 5 % sur 120 mois : 1 060,66 € ; 150 000 € à 1,5 % sur 180 mois : 931,11 €) ; invariants (capital remboursé = montant, solde final nul, intérêts décroissants) ; 9 mutations détectées (5 sur le calcul, 4 sur la page : formulaire en POST, valeur saisie répétée dans une erreur, résultat sans validation, tableau tronqué) ; mesure mobile (0 page qui défile, 0 cible trop petite, page de résultat incluse) ; suite complète verte.
- **Non vérifié** : comparaison avec le simulateur d'un établissement réel ; clavier et lecteur d'écran sur le tableau repliable.

### Lot H1 : pages d'accès, police, réseaux sociaux, cibles tactiles
- **Poppins servie par l'application.** L'identité « xi » des pages d'accès annonçait Poppins sans la charger (repli silencieux sur la police du système : visible sur les captures). Les quatre graisses utilisées (400, 500, 600, 700), sous-ensemble latin (accents français, œ, €), sont déclarées en `@font-face` dans `accounts/static/css/xxl-ancien.css` et servies depuis `accounts/static/fonts/` (4 × ~8 Ko, `font-display: swap`) ; la licence SIL OFL est livrée avec (`OFL-Poppins.txt`). **Aucune requête vers un tiers.** Les fichiers viennent de Google Fonts (téléchargés une fois, signature `wOF2` vérifiée). Tests : chaque graisse utilisée est déclarée, chaque source est locale, existe et est un woff2 valide, repli système conservé, aucun hôte tiers dans la feuille ; quatre mutations détectées (source externe, fichier absent, fichier corrompu, graisse retirée).
- **Réseaux sociaux : plus d'adresse inventée.** Les quatre liens du pied de page pointaient vers les pages d'accueil de facebook.com, twitter.com, linkedin.com et instagram.com, pas vers un profil de l'entreprise. Ils sont désormais fournis par l'environnement (`SOCIAL_FACEBOOK_URL`, `SOCIAL_TWITTER_URL`, `SOCIAL_LINKEDIN_URL`, `SOCIAL_INSTAGRAM_URL`) et **absents tant qu'ils ne sont pas renseignés** (le bloc entier disparaît). `core/reseaux_sociaux.py` n'accepte qu'une adresse `https` simple (hôte présent, sans identifiants, sans espace, 300 caractères au plus) : `javascript:`, `data:`, `http:` et les adresses relatives au protocole sont refusés, une valeur invalide ne masque pas les autres. À faire côté exploitation : renseigner les quatre variables avec les vrais profils (`deploy/` ne les déclare pas encore).
- **Cibles tactiles des pages d'accès** : la marque, la navigation, « Mot de passe oublié », « Pas encore de compte », « Retour », « Détails » et le lien d'évitement passent à 44 px. `mesure_mobile.py` parcourt maintenant aussi les pages d'accès (visiteur anonyme) et **échoue aussi sur une cible trop petite** : 105 motifs de page, 0 défilement horizontal, 0 cible de moins de 44 px à 320, 375 et 768 px.
- **Effet de la police sur la mise en page** : Poppins est plus large que la police du système ; sur la page de connexion à 640 px, l'émoji de la phrase d'essai gratuit passe seul à la ligne. Non corrigé (cosmétique).
- **Non traité** : le texte des conditions générales (faux texte) attend le texte réel ; je n'ai pas inventé de texte juridique.

### Lot H2 : conditions générales d'utilisation versionnées
Le faux texte (lorem ipsum) de la fenêtre « Détails » de la création de compte est remplacé par un lien vers une page publique alimentée par un **document juridique versionné** : brouillon puis version publiée figée, avec empreinte SHA-256, dates de publication et d'entrée en vigueur, publication refusée tant que le texte porte une marque de brouillon. Le texte fourni des CGU est chargé comme **brouillon** (« Projet soumis à validation ») et affiché comme tel. Détail, cycle de vie et reste à faire : `docs/DOCUMENTS_JURIDIQUES.md`. Mesure mobile : la nouvelle page (texte long de 17 articles) ne défile pas horizontalement et n'a aucune cible de moins de 44 px.

### Lot H3 : lecture seule, les champs sont désactivés (et le serveur refuse de toute façon)
Un membre en lecture seule qui ouvrait un formulaire par « Détail » ou « Modifier » voyait des champs modifiables sans bouton d'enregistrement. Trois niveaux, chacun vérifié :
1. **Interface** : le composant de formulaire enveloppe ses champs dans un `fieldset disabled` sans le droit d'écrire (`peut_ecrire`, refus par défaut), de même chaque section des neuf gabarits de saisie directs ; la note « Vous consultez cette fiche en lecture seule » et l'absence du bouton restent. Un formulaire GET (recherche, simulation) n'est jamais désactivé. Les champs désactivés restent lisibles (texte et contraste conservés, fond de page), pas le gris illisible du navigateur.
2. **Serveur** : toute écriture d'un membre en lecture seule est refusée (403) par le middleware, indépendamment de l'interface. Un test prend **chaque formulaire d'écriture que le parcours d'un gérant atteint** (plus de 40 adresses) et envoie la requête à la main en tant que membre en lecture seule, comme le ferait quelqu'un qui réactive les champs depuis les outils du navigateur : tout est refusé et **aucune ligne n'est créée ni supprimée** (comptage de tous les modèles métier avant et après). Le même test vérifie que ces adresses répondent bien à un collaborateur (le refus vient du rôle, pas d'une adresse fausse).
3. **Sans régression** : pour un gérant et un collaborateur, le même parcours trouve toujours des champs modifiables (plus de 15 pages).
- **Contre-épreuves** : une section de bail non désactivée, le composant jamais désactivé, l'écriture en lecture seule plus refusée côté serveur, un refus limité aux seuls DELETE : les quatre sont détectées.
- **Limites** : un champ `disabled` n'est pas focalisable et son texte est plus difficile à sélectionner ou copier selon le navigateur ; je n'ai pas basculé les champs texte en `readonly` (plus facile à lire et copier mais ne couvre ni les listes ni les cases à cocher). Pas d'essai au lecteur d'écran. Il n'existe toujours pas d'écran de consultation distinct : les listes ouvrent le même formulaire, désactivé.

## 12. Refonte « UI Premium V2 » (audit : `docs/ux/AUDIT_FORMULAIRES_ET_INTERFACES_V2.md`)

Décisions validées : palette et typographie V2 remplacent Sérénité ; texte courant à 16 px (l'existant) ; **barre haute conservée** (la barre latérale n'est dans aucun lot, elle pourra faire l'objet d'un lot séparé après le prototype). Lots L0 (fondations), L1 (composants), L2 (prototype) puis **arrêt pour validation**.

### Lot L0 : fondations (jetons, typographie)
**Jetons** (`static/css/serenity.css`, les noms existants sont conservés : aucun composant n'a changé de règle de couleur) : émeraude `#14694A` (actions), forêt `#123E2D` (en-tête), fond `#F7F9F8`, surfaces blanches, texte `#172520`, secondaire `#52635B`, teinte de sélection `#E5F3EB`, surface douce `#F1F5F2` ; palette sombre propre `#101915` / `#17231D` / `#EEF5EF` / marque `#8BD5AC` (pas une inversion du clair). Nouveaux jetons : `surface-douce`, `teinte`, `discret`, `bordure-champ` ; échelle d'espacement 4/8 à 64 px (`--espace-1` à `--espace-9`) ; rayons 16 px (panneaux) et 9 px (champs, boutons) ; ombre flottante réservée aux fenêtres ; durées 120 et 200 ms (le mouvement réduit reste respecté).

**Deux écarts volontaires avec les maquettes**, chacun testé dans les deux palettes : (1) la **bordure de champ** est un jeton propre à 3,2 à 3,6:1 (clair) et 3,8 à 4,9:1 (sombre) au lieu de la bordure de carte de la maquette (1,25:1 et 1,46:1, sous les 3:1 de WCAG 1.4.11) ; la bordure de carte et les séparateurs restent discrets ; (2) le **texte discret** (aides, métadonnées) est `#5B6C63` (5,1:1 sur la surface douce) au lieu de `#68796F` (4,19:1).

**Typographie** : Inter, police variable 400 à 700, sous-ensemble latin (accents français, œ, €), **auto-hébergée** (`static/fonts/inter-latin-variable.woff2`, 48 Ko, licence SIL OFL jointe), aucun appel à un tiers. Titres : page 34 px (28 px sur mobile), section 22 px, poids 650, interlettrage resserré ; chiffres à chasse fixe pour les indicateurs.

**Stabilité visuelle** (mesurée, Inter réellement chargée) : le seul remplacement de la police de repli par Inter déplaçait la page.

| Configuration | CLS accueil | mandats | prêts | simulation | équipe |
|---|---|---|---|---|---|
| Inter seule (`swap`) | 0,046 | 0,237 | 0,083 | **0,397** | 0,109 |
| + police de repli aux métriques d'Inter | 0,032 | 0,033 | 0 | 0,036 | 0,067 |
| + préchargement de la police (livré) | **0** | **0** | **0** | **0** | **0** |

La police de repli « Inter Repli » reprend `Arial` avec `size-adjust`, `ascent-override` et `descent-override` **mesurés dans Chromium** sur un texte français (106,37 % / 91,1 % / 22,66 % en graisses courantes ; 101,5 % / 95,47 % / 23,74 % en graisses fortes, avec un vrai gras plutôt qu'un gras synthétisé). Cible indicative : CLS ≤ 0,1.

**Performance** (`docs/ux/verification/mesure_performance.py` + `.mjs`, médiane de 5 ouvertures, Chromium local à 1 024 px, six pages) : LCP inchangé dans le bruit de mesure (44 à 56 ms avant, 44 à 56 ms après), CLS 0, CSS 20,3 → 23,8 Ko, police 0 → 48,4 Ko. **Limites** : ressources locales sans réseau ni compression, une machine, Chromium seul ; ce sont des mesures de laboratoire comparables entre elles, pas des données de terrain ; l'INP n'est pas mesuré.

**Vérifications** : 2 696 tests verts ; 111 motifs de page à 320, 375 et 768 px sans défilement horizontal ni cible de moins de 44 px ; contrastes testés dans les deux palettes (texte 4,5:1, contour de champ 3:1) ; contre-épreuves (bordure de champ ramenée à la bordure de carte, repli ajusté retiré, préchargement retiré, texte discret trop clair), toutes détectées. Captures avant/après : `docs/ux/captures/v2-l0/` (accueil et liste à 1 024 px, formulaire de mandat à 375 px en clair et en sombre).

**Pas encore concerné** : les pages d'accès (feuille « xi », Poppins) rejoignent Sérénité au lot L3.


### Lot L1 : composants de formulaire communs
Ils s'ajoutent au composant existant `composants/formulaire.html` (un seul système, pas un second).
- **Résumé d'erreurs** (`composants/resume_erreurs.html`) : alerte `role="alert"` qui compte les erreurs, liste chaque champ (libellé, premier message, lien vers le champ) puis les erreurs globales, et conserve la phrase « ce que vous avez saisi reste affiché ». `static/js/formulaire.js` lui donne le focus à l'ouverture ; sans script, l'alerte reste annoncée. Il remplace le bandeau générique et la ligne d'erreur globale.
- **Section** : `{% section_formulaire titre="…" aide="…" facultatif=True scindee=True id="…" %}` (groupe nommé, « (facultatif) » en toutes lettres, titre à côté des champs sur grand écran). Appel mal formé refusé à la compilation.
- **Actions** (`composants/actions_formulaire.html`) : principale, secondaire (`retour_libelle`), puis destructrice à l'écart (lien vers une confirmation, visible avec `peut_supprimer`).
- **Mot de passe** : bascule afficher/masquer, cachée tant que le script n'est pas chargé, `aria-pressed`, `aria-controls` ; la politique de mots de passe et la valeur ne sont pas touchées.
Vérifié dans Chromium : focus du résumé, liens vers les champs, bascule, ordre des actions, cibles de 44 px, aucune erreur JavaScript. 2 723 tests verts ; 111 motifs de page sans défilement horizontal à 320/375/768 px.

### Lot L2 : prototype, formulaire de mandat de gestion (`md_reg/formulaire.html`)
Première migration d'une enveloppe écrite à la main vers les composants L1 : deux sections nommées (« Informations principales », « Conditions et honoraires (facultatif) »), un résumé unique qui couvre les **deux** formulaires soumis ensemble (`form_secondaire`), actions ordonnées, lecture seule inchangée (un `fieldset disabled` commun, serveur toujours refusant l'écriture). Au passage : les cases à cocher ont un rendu par jetons (contour à 3:1, état coché, focus) au lieu du rendu natif, et la grille de section place le lien « Ajouter un propriétaire », les observations et les cases sur toute la largeur. 2 729 tests verts ; 111 motifs de page sans défilement horizontal ni cible de moins de 44 px. Captures : `docs/ux/captures/v2-l2/`.
