# Audit UX/UI et plan par phases (2026-12-03)

Audit mené sur le code réel avant toute modification. **Rien n'est présenté comme terminé sans preuve** : les colonnes « Fait » renvoient à un test, les limites sont écrites en clair.

## Ce qui existe déjà (à conserver)

- **Design system « Sérénité »** (`static/css/serenity.css`, 223 lignes) : jetons de couleur, d'espacement et de rayon, focus visible, zone cliquable de 44 px, lien d'évitement. Il est sain.
- **Navigation par activités** (`core/navigation.py`, balise `{% menu_principal %}`) : groupes, sous-navigation, rubrique courante repérée par `aria-current`.
- **Tableau de bord** (`annonces/home.py`, `construire_accueil`) : **piloté par les données réelles** (loyers impayés, mandats, échéances de prêt, travaux, conformité), limité au périmètre de l'utilisateur, et une panne de lecture n'empêche pas d'afficher les actions urgentes. Aucun indicateur fictif.

## Problèmes constatés (mesurés)

| N° | Constat | Mesure |
|---|---|---|
| U-1 | **Deux systèmes visuels coexistent.** 38 gabarits héritent de `base_app.html` (Sérénité) ; **44 héritent de cinq bases historiques** (Bootstrap, Font Awesome, `accounts.css`) : comptabilité (19), comptes (11), extranet (5), travaux (4), finance (4). | 117 gabarits d'application |
| U-2 | **La navigation disparaît en changeant de module.** Les bases historiques n'affichaient ni le menu principal, ni le lien d'évitement, ni le repère `main`. | comptabilité, finance, travaux, extranet |
| U-3 | Styles en ligne dispersés (`style="…"`) et couleurs en dur. | 38 occurrences |
| U-4 | Les pages de comptes (`base_accounts`, 11 gabarits) ont chacune leur feuille de style (`creation-de-compte*.css`, etc.). | 9 feuilles dédiées |
| U-5 | Une rangée de liens `btn btn-link` en guise de navigation locale de la comptabilité, sans étiquette. | `base_cptable.html` |

## Fait dans cette phase (A : coque commune)

| Changement | Preuve |
|---|---|
| Les quatre modules historiques (comptabilité, travaux, finance, extranet) affichent la **même navigation principale**, le lien « Aller au contenu » et un repère `<main id="contenu">` unique (`templates/coque_entete.html`) | `tests/test_coque_commune.py` |
| Le menu repère la **rubrique courante** (`aria-current`) dans ces modules : comptabilité et prêts sous « Finance », travaux sous « Travaux », propriétaires sous « Location » | idem |
| La rangée de liens de la comptabilité devient une navigation étiquetée (`<nav aria-label="Comptabilité">`) | idem |
| `serenity.css` est chargée **avant** Bootstrap dans ces bases : pour les règles communes, Bootstrap garde la main, donc le contenu historique ne change pas d'aspect | **non vérifié visuellement** (voir limites) |

## Phases suivantes (non commencées)

| Phase | Contenu | Pourquoi pas encore |
|---|---|---|
| B | Migrer les gabarits historiques vers `base_app.html` module par module, retirer Bootstrap et Font Awesome | demande une vérification visuelle écran par écran |
| C | Composants communs : tableaux, formulaires, filtres, états vides, modales (dette UI-2) | dépend de B |
| D | Tableau de bord par rôle (gérant, collaborateur, lecture seule) et suivi de tendances à partir de données réelles | le tableau de bord actuel est déjà fondé sur les données ; l'enrichir exige de choisir les indicateurs avec un utilisateur réel |
| E | Mobile : structure adaptée (pas seulement une largeur réduite), mode sombre | vérification sur appareils |
| F | Retirer les styles en ligne et unifier les pages de comptes | après B |

## Limites (honnêteté)

- **Aucune vérification visuelle n'a été faite** : pas de navigateur piloté dans cet environnement, donc ni capture d'écran, ni test aux points de rupture 320, 768, 1024 et 1440 px. Les tests vérifient la **structure** (navigation, repères, accessibilité), pas le rendu.
- L'effet exact de la cohabitation Sérénité et Bootstrap sur la mise en page des anciens écrans reste à contrôler à l'œil.
- Aucune règle métier, aucun modèle, aucune permission n'a été modifié.
