# 05 — Audit UX/UI et accessibilité

Date : 24 novembre 2026 · Mission 1 : aucun code modifié.
**Limite essentielle : aucun navigateur n'a été ouvert.** Tout ce qui dépend du rendu visuel (affichage effectif, mobile, débordements, comportement des fenêtres modales) est **À VÉRIFIER**. Les constats ci-dessous portent sur le **code des gabarits et des feuilles de style**, relu sur échantillon : les gabarits n'ont pas tous été lus ligne à ligne.
Preuves : **[V]** vérifié par moi (commande) · **[C]** confirmé par lecture du code des gabarits (relecture) · **[A]** à vérifier au navigateur. Gravité : CRITICAL · HIGH · MEDIUM · LOW · INFO.

## 1. Deux familles d'interface

| Critère | Famille A : `base_app.html` | Famille B : `base_cptable`, `base_extranet`, `base_finance`, `base_travaux` |
|---|---|---|
| Modules | `accounts` (partiel), `annonces`, `md_GED`, `md_reg` | `md_cptable`, `md_extranet`, `md_finance`, `md_travaux` (et le design exporté des pages de compte) |
| Feuilles de style | `serenity.css` seule, jetons testés (contrastes AA) | Bootstrap, FontAwesome, `accounts.css`, styles en ligne |
| Navigation | menu global à 9 entrées, `aria-current`, fil d'Ariane, lien d'évitement | une rangée de liens propre au module ; **pas de menu global, pas de retour à l'accueil** |
| Repères HTML | `header`, `nav`, `main`, `footer` | `div` seulement ; **pas de `doctype`** [V] ; **pas de `main`** [V] |
| Formulaires | partiel `champ_formulaire.html` : libellé lié, « obligatoire », erreurs liées | boucle recopiée, erreur non reliée au champ |
| Suppression | page de confirmation | lien direct dans la liste (la vue supprime en GET, cf. SEC-03) |
| Tableaux | `caption`, `th scope`, `aria-label` par action, défilement | Bootstrap simple, liens identiques répétés |
| États vides | texte utile et action | « Pas de données » en rouge |
| Messages | `role=alert` / `role=status` | seulement `error` et `success` ; `\|safe` |
| JavaScript | aucun | jQuery, Bootstrap, htmx, scripts propres |

## 2. Constats

| ID | Gravité | Constat | Preuve | Fichier | Impact | Recommandation | Effort | Dépendances |
|---|---|---|---|---|---|---|---|---|
| UX-01 | **HIGH** | **Deux navigations sans lien** : entrer en Comptabilité, Travaux, Extranet ou Prêts fait perdre le menu global ; on ne revient qu'en modifiant l'URL | [C] | `base_cptable.html:27-54`, `base_extranet.html`, `base_travaux.html:32-51`, `base_finance.html` | utilisateur piégé dans un module | migrer chaque module sous `base_app.html` | cf. §3 | — |
| UX-02 | **HIGH** | **Menu Travaux : trois entrées (« Odre de service », devis, intervention) pointent toutes vers `inscription_extranet`** | [V] | `md_travaux/templates/base_travaux.html:38-52` | navigation trompeuse, faute de frappe | corriger ou retirer | 0,5 h | — |
| UX-03 | **HIGH** | **Aucune pagination, recherche, filtre ni tri** dans les listes | [V] 0 occurrence | tous les gabarits de liste | listes interminables ; recherche impossible | pagination et recherche sur mandats, documents, comptes, propriétaires | 8 à 12 h | DB-20 |
| UX-04 | **HIGH** | **Pages 404, 403 et 500 absentes ou vides** : aucun handler déclaré ; `404_page.html` est un modèle vide ; pas de `500.html` | [V] | `src/urls.py`, `templates/error-pages/404_page.html` | message technique, aucun retour | pages sous `base_app.html` avec retour à l'accueil | 3 h | — |
| UX-05 | **HIGH** | **Anciens formulaires : erreurs non liées aux champs**, pas d'indication « obligatoire », pas d'erreur globale | [C] | `add-cpt.html:17-27`, `login.html:41-48` | utilisateurs de lecteurs d'écran perdus ; erreurs peu visibles | passer sur `champ_formulaire.html` | 6 h | UX-01 |
| UX-06 | **HIGH** | **Anciens modules sans repères ni `doctype`** : pas de lien d'évitement, de `main` ni de `nav` ; mode de compatibilité probable | [V] `doctype` absent, [C] reste | `base_cptable.html`, `base_extranet.html`, `base_finance.html`, `base_travaux.html` | accessibilité dégradée ; rendu imprévisible | disparaît avec la migration vers `base_app.html` | inclus UX-01 | — |
| UX-07 | MEDIUM | **Suppression sans confirmation dans les anciennes listes** (lien « Supprimer ») | [C] lien, [V] vue qui supprime en GET | `list-compte.html:42` | suppression par erreur ou par CSRF | confirmation puis POST (cf. SEC-03) | inclus SEC-03 | — |
| UX-08 | MEDIUM | **Repérage de la page courante absent** hors 4 modules : `nav_actif` n'est jamais passé pour Travaux, Prêts, Comptabilité, Extranet | [C] | `base_app.html:19-23` | l'utilisateur ne sait pas où il est | contexte commun plutôt que variable par vue | 2 h | — |
| UX-09 | MEDIUM | **Messages anciens** : seuls `error` et `success` affichés, `warning` et `info` perdus ; `\|safe` | [C] | `messages.html:3-7`, `code-messages/error.html` | messages perdus | un seul gabarit de messages | 2 h | — |
| UX-10 | MEDIUM | **Pages de compte (design exporté)** : images décoratives avec des `alt` parasites (« Group », « Vector 134 »…), chemins `img/…` relatifs cassés dans la page de réinitialisation statique | [C] | `login.html:19`, `index_creation_compt.html`, `reinitialisation-du-mot-de-passe.html:68-109` | bruit pour les lecteurs d'écran ; images absentes | `alt=""` ; retirer le doublon après vérification | 1,5 h | — |
| UX-11 | MEDIUM | **Texte de développement et anglais visibles** : « Hello landry » (un prénom en dur), « Welcome », « Home » ; fautes (« Odre », « exellence », « Découvrer ») | [V] pour « Hello landry » et « Welcome » | `md_finance/pages/index.html:10`, `base_travaux.html:29`, `login.html:21-22` | image d'inachevé | corriger | 2 h | — |
| UX-12 | MEDIUM | **Chartes et CSS dupliquées** : 17 feuilles dans `accounts/static/css` et 25 dans `annonces/static/css`, jQuery et Bootstrap en plusieurs copies ; 84 styles en ligne ou couleurs en dur dans 33 gabarits (chiffre mêlant images et styles) | [C] | `*/static/`, gabarits | poids, divergences ; **non couvert par les tests de contraste** | inventorier l'usage réel, puis retirer ; étendre le test de jetons | 4 h | UX-01 |
| UX-13 | MEDIUM | **Anciens tableaux** : pas de conteneur défilant, pas de `caption`, liens « Détail » et « Supprimer » identiques répétés, colonne « N° » = compteur de boucle | [C] | `list-compte.html:24-54` | débordement probable sur mobile ; accessibilité | gabarit de tableau commun | inclus UX-01 | — |
| UX-14 | MEDIUM | **État vide ancien** : « Pas de données » en rouge, sans action | [C] | `list-compte.html:46-50` | rien n'est proposé à l'utilisateur | partiel d'état vide avec action | 1 h | — |
| UX-15 | LOW | **Libellés incohérents** : « Extranet » contre « Espace propriétaires » ; titres de page avec noms de code (`MD_COMPTABLE`) ; MAJUSCULES dans les anciens modules | [C] | `base_extranet.html:33`, `base_cptable.html:17` | confusion | glossaire de libellés | 2 h | — |
| UX-16 | LOW | **Menu à neuf entrées dans une barre qui passe à la ligne** ; pas de bouton de menu repliable ; pas de déconnexion visible dans le menu | [C] + [A] rendu | `base_app.html`, `serenity.css:65,73` | mobile à vérifier | à tester au navigateur | 2 h | — |
| UX-17 | INFO | **Pop-ups de conditions** : piégeage du focus, fermeture au clavier et rôle `dialog` non vérifiés ; `alt="icon-close"` sur un bouton de fermeture | [A] | `accounts/static/js/accounts.js`, `base_accounts.html:132` | — | tester ; utiliser `<dialog>` | 3 h | — |

## 3. Points forts à préserver

`serenity.css` (contrastes testés, focus visible de 3 px, cibles de 44 px, `prefers-reduced-motion`), le partiel `champ_formulaire.html`, la page `confirmer.html`, les états vides du shell avec action, `lang="fr"`, le lien d'évitement, les tableaux modernes (`caption`, `th scope`, défilement horizontal). [C]

## 4. Refonte proposée, sans supprimer de fonctionnalité

| Étape | Contenu | Effort |
|---|---|---|
| 1 | Socle : partiels `fil.html`, `confirmer.html` générique (celui de la GED est réutilisable), `liste_vide.html` ; pages 403, 404, 500 ; contexte commun pour `nav_actif` | 6 h |
| 2 | Quick wins de contenu : liens du menu Travaux, anglais et fautes, `alt` décoratifs | 4 h |
| 3 | Migrer module par module sous `base_app.html` (remplacer l'héritage, le menu, le fil, les messages, les champs et les tableaux) : Travaux 8 h, Extranet 6 h, Prêts 6 h, Comptabilité 12 h (gabarit générique de liste et de formulaire pour ses six sous-ensembles de même forme) | 32 h |
| 4 | Pages de compte sur `serenity.css` : un formulaire par page, `h1`, pas d'images décoratives ; conserver les trois types d'inscription ; `<dialog>` pour les conditions | 8 h |
| 5 | Pagination, recherche et tri sur les listes principales | 10 h |
| 6 | Nettoyage des feuilles et scripts hérités après inventaire d'usage ; étendre `test_design_tokens.py` à tous les gabarits | 4 h |
| | **Total indicatif** | **≈ 64 h** |

Ordre : étape 1, puis 2, puis chaque module de l'étape 3 **avec** la correction de sécurité du même module (SEC-02 et SEC-03), pour ne toucher chaque module qu'une fois.

## 5. À vérifier au navigateur

Rendu mobile du menu, débordement des anciens tableaux, affichage effectif des erreurs de formulaire, fenêtres modales (focus et clavier), lisibilité de l'accueil, comportement des vues de suppression, parcours critiques (inscription, création d'un mandat, dépôt d'un document).
