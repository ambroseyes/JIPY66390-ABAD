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
