# Audit des formulaires et des interfaces — référence « UI Premium V2 »

Date : 5 décembre 2026. **Étape 1 (audit) et étape 2 (plan) du protocole. Aucun code de l'application n'a été modifié** : ce document est le seul fichier ajouté. Statut : audit **VERIFIED** (chiffres recalculés par script sur le dépôt) ; refonte **READY**, en attente de validation du plan.

Sources : le dépôt (branche `feat/acceptation-inscription`, 2 686 tests verts), le dossier `XXL-LOCKIMMO_UI_Premium_V2` (6 maquettes, `design.css`, `design-tokens.json`, `PROMPT-IMPLEMENTATION.md`) et les deux prompts fournis. Les maquettes sont lues comme une **direction visuelle**, pas comme du code à reprendre (elles contiennent des styles en ligne, des données fictives et des simulations).

## 1. Ce que proposent les références, et ce qu'on n'en reprendra pas

| Élément de la maquette | Décision proposée | Raison |
|---|---|---|
| Palette verte (#14694A émeraude, #123E2D forêt, menthe, sauge), surfaces blanches, texte #172520 | À adopter comme jetons de Sérénité | Identité demandée |
| Typographie Inter, corps 14 px, titres 34/22 px | Inter **auto-hébergée** (licence OFL, comme Poppins) ; **corps 15–16 px**, non 14 | 14 px réduit la lisibilité pour un usage administratif prolongé |
| Champs 46 px, rayon 9 px, panneaux 16 px | À adopter | Cibles ≥ 44 px, cohérent avec l'existant |
| **Bordure de champ `#e1e8e3`** | **À ne pas reprendre pour les champs** | Contraste 1,25:1 sur blanc (clair) et 1,46:1 (sombre) : sous les 3:1 exigés pour reconnaître un champ (WCAG 1.4.11). Séparateurs et cartes : acceptable. Notre charte actuelle impose déjà ≥ 4,5:1 sur le contour des champs |
| `quiet` (#68796f) sur fond teinté (#f1f5f2) | À corriger | 4,19:1 pour du texte (< 4,5) |
| Série « attendu » du graphique (`chart-alt` #a6cbb5) | À corriger | 1,77:1 (clair), 2,81:1 (sombre) : sous 3:1 ; ajouter motif ou libellé direct |
| Bouton « Créer mon compte » **désactivé** tant que la case n'est pas cochée | **Non** | Un bouton désactivé n'explique rien ; le serveur et le formulaire actuel réaffichent l'explication |
| Mot de passe « au moins 12 caractères » | **Non repris** | La politique de mot de passe du produit ne change pas sans validation |
| Indicateurs « + 6 ce trimestre », « + 2 points sur un mois », « 93,6 % de l'objectif » | **Non** | Aucune série chronologique ni objectif en base : ce seraient des KPI inventés |
| Sélecteur d'agence « Horizon » | **Non** | Le modèle est « une agence par utilisateur » ; on affiche le nom de l'agence, sans menu |
| « Simulation des permissions » (Consultation / Modification) | **Non** | Aucun interrupteur ne doit accorder un droit ; les droits viennent du serveur |
| Pictogramme de marque, icônes sociales (lettres), illustration | Provisoires | À remplacer par le logo et les icônes officiels |
| Sidebar blanche à groupes (Gestion / Préférences) + barre haute | **À décider** (voir §7) | Changement de structure de toute l'application |
| Sélecteur Clair / Sombre / Système (contrôle segmenté) | À adopter | Décision déjà validée ; `data-theme` + `data-theme-preference` |
| Palette sombre | À adopter après correction des contrastes | Texte, marque et focus passent largement ; seules les lignes et `chart-alt` échouent |

Contrastes recalculés sur la palette V2 : texte `ink` 15,9:1, `muted` 6,4:1, marque sur surface 6,7:1, bouton plein 6,7:1, erreur 6,8:1, anneau de focus 4,4:1 — conformes. Les trois échecs sont ci-dessus.

## 2. Inventaire des formulaires

**37 classes de formulaire Django** (36 instanciées sans contexte par mon script, une n'a pas pu l'être), **43 balises `<form>` dans les gabarits de l'application** (37 en écriture POST, 6 de recherche ou de filtre en GET ; 3 autres balises proviennent de rapports de couverture ignorés par git et ne comptent pas).

| Module | Classes | Gabarits `<form>` | dont POST |
|---|---|---|---|
| `accounts` (accès, inscription, réinitialisation) | 7 | 8 | 8 |
| `core` (équipe, invitations, recherche) | 3 | 8 | 6 |
| `md_reg` (mandats, projets, propriétaires) | 5 | 3 | 3 |
| `md_locative` (baux, locataires, règlements, relances) | 4 | 10 | 9 |
| `md_finance` (prêts, échéances, simulation) | 4 | — (composant) | — |
| `md_cptable` (comptabilité) | 6 | 1 | 0 |
| `md_conformite` | 4 | 6 | 6 |
| `md_GED` (documents) | 2 | 3 | 3 |
| `md_travaux` | 1 | — (composant) | — |
| `md_extranet` | 1 | 1 | 1 |
| gabarits transverses (suppression, recherche) | — | 3 | 1 |

Répartition par mode de rendu : **21 gabarits utilisent le composant** `composants/formulaire.html` (Sérénité) ; **9 gabarits répètent l'enveloppe à la main** (échéance de conformité, document, classeur, bail, locataire, règlement, relance, propriétaire, mandat/projet) ; **8 formulaires d'accès** utilisent un troisième système (`xi-*`, `xxl-ancien.css`) ; équipe : 5 formulaires POST en ligne ; confirmations de suppression : 3 gabarits en variante.

Formulaires les plus longs (champs, dont obligatoires) : entreprise 15 (13), professionnel 14 (12), dossier de travaux 12 (6), particulier 11 (9), extranet 11 (7), prêt 11 (7), bail 11 (5), autres informations de mandat 11 (0). **8 formulaires dépassent 10 champs.**

Profils : lecture seule (consulte, ne peut pas enregistrer), collaborateur (écrit), gérant (écrit, supprime, gère l'équipe) ; visiteur anonyme pour les pages d'accès. Les droits sont appliqués par le serveur (middleware) et vérifiés par test.

## 3. Constats, avec preuves

Gravité : **A** bloquant ou risque, **B** impact utilisateur fort, **C** confort.

### Compréhension et organisation
| # | Gravité | Constat | Preuve |
|---|---|---|---|
| 1 | B | **Trois systèmes de formulaire** coexistent : Sérénité (21 gabarits), enveloppes manuelles (9), identité « xi » (8). Mêmes champs, présentations différentes (obligatoire : « (obligatoire) » dans l'application, « * » rouge dans les pages d'accès) | `templates/composants/formulaire.html`, 9 gabarits `*_form.html`, `accounts/templates/accounts/_champ_xi.html` |
| 2 | B | **Intitulés d'action génériques** : « Terminer » (3 pages d'inscription), titre « Création de compte : étape 02 » (le numéro d'étape tient lieu de tâche) | `register-*.html` ; le titre de la maquette est orienté tâche (« Créez votre espace ») |
| 3 | B | **Formulaires longs en pile** : 8 formulaires > 10 champs ; l'entreprise (15 champs) n'a que 2 sections repliables | `accounts/forms.py`, `register-entrep.html` |
| 4 | C | Section « facultatif » des mandats (11 champs, 0 obligatoire) présentée sous le même niveau que le reste | `md_reg/forms.py` `AutreInfosForm` |

### Saisie, validation, erreurs
| # | Gravité | Constat | Preuve |
|---|---|---|---|
| 5 | B | **Résumé d'erreurs sans liste ni liens** : un bandeau générique « Le formulaire contient des erreurs… » ; pas de focus sur le premier champ en erreur ; le lecteur d'écran n'a pas la liste | `composants/formulaire.html` |
| 6 | B | **Aucun comportement dynamique** : 0 champ conditionnel, 0 liste cherchable, 0 ligne répétable, 0 aperçu de pièce jointe. Les listes de propriétaires, comptes et classeurs sont des `<select>` simples | seuls `soumission.js`, `navigation.js`, `accounts.js` existent côté formulaires |
| 7 | B | **Pas d'alerte de perte de saisie** (aucun `beforeunload`) ; un clic sur « Annuler » ou un lien du menu perd tout | recherche : 0 occurrence |
| 8 | C | **Pas de bascule afficher/masquer le mot de passe** sur l'inscription, la connexion et la réinitialisation : aucun gabarit routé n'en a (recherche dans `accounts/`, `templates/`, `static/js/` : seule la bibliothèque jQuery tierce correspond) | `accounts/templates` |
| 9 | C | **`autocomplete` quasi absent** : 11 occurrences seulement pour 37 formulaires (`accounts` 4, `core` 3, `md_finance` 3, `md_cptable` 1, les autres modules 0) ; adresse, téléphone, code postal n'en ont pas | `grep autocomplete` dans les `forms.py` |
| 10 | C | Montants : champs texte avec virgule acceptée dans la saisie (bon), mais aucune aide de format ni alignement chiffré | `md_cptable/forms.py` |
| 11 | — | **Points forts à préserver** : validations serveur riches (42 points de validation : validateurs et méthodes `clean`), pièces jointes contrôlées (taille et type, `md_GED/validators.py`), verrou de double envoi (`soumission.js`), CSRF, `novalidate`, libellés toujours visibles, erreur associée au champ (`aria-describedby`) | tests existants |

### Actions et soumission
| # | Gravité | Constat | Preuve |
|---|---|---|---|
| 12 | C | État de chargement présent (verrou, rotation) mais **pas de retour de succès structuré** (message en haut de la page suivante) ni de toast | `soumission.js`, `messages_app.html` |
| 13 | C | **Trois gabarits de confirmation de suppression** différents | `templates/confirmer_suppression.html`, `md_GED/confirmer.html`, `md_reg/confirmer.html` |
| 14 | C | Pas d'« Enregistrer comme brouillon » : **non justifié** (aucune notion de brouillon métier) — à ne pas créer | — |

### Sécurité (aucune faille constatée ; points d'attention)
| # | Gravité | Constat | Preuve |
|---|---|---|---|
| 15 | — | Écriture d'un membre en lecture seule : refusée par le serveur sur **plus de 40 formulaires**, sans effet en base ; champs désactivés côté interface | `tests/test_lecture_seule_champs.py` |
| 16 | — | Aucune politique CSP : un script d'initialisation du thème en ligne fonctionnerait, mais on le livrera **en fichier local bloquant** pour rester compatible avec une CSP future | `src/settings.py` |
| 17 | A (futur) | Si la refonte ajoute des champs dynamiques ou conditionnels, ne jamais s'y fier pour la sécurité : le serveur valide tout | règle du prompt |

### Accessibilité et responsive (mesuré)
111 motifs de page mesurés dans un navigateur à 320, 375 et 768 px : **0 défilement horizontal, 0 cible de moins de 44 px**. Contrastes des jetons actuels testés dans les deux palettes. **Non mesuré** : lecteur d'écran, navigation clavier complète des formulaires, zoom 200 %, Safari/WebKit et Firefox (seul Chromium est disponible), 1 440 et 1 920 px.

## 4. Composants : l'existant et ce qu'il faut

| Composant proposé | Existe ? | Action |
|---|---|---|
| TextInput, TextArea, Select, Checkbox | `champ_formulaire.html` + classes `.champ`, `.case` | Adapter (jetons V2) |
| NumberInput, DateInput | `type=date` côté Django ; montants en texte | Adapter (aide de format, alignement) |
| FieldGroup, FormSection | `<fieldset class="carte">` répété à la main | **Créer** un composant de section (titre, aide, grille) |
| FormActions | boutons répétés | **Créer** (principale / secondaire / destructrice) |
| FormErrorSummary | bandeau générique | **Refaire** (liste, liens, focus) |
| ValidationMessage, HelpText | `.erreur`, `.aide-champ` | Adapter (icône + texte, jamais la couleur seule) |
| PasswordField (afficher/masquer) | non | **Créer** (sans changer la politique) |
| Switch, SegmentedControl | non | **Créer** (sélecteur de thème ; interrupteurs de préférences si besoin réel) |
| SearchableSelect | non | **À justifier** : seulement si une liste réelle dépasse un seuil (propriétaires, comptes) |
| DynamicField, RepeaterField | non | **À justifier** : aucun cas métier avéré aujourd'hui ; ne pas créer d'avance |
| FileUpload (aperçu) | simple champ fichier | Adapter (nom, taille, type autorisés, aperçu image) |
| Dialog | `<dialog>` natif (inscription) | Adapter (focus restauré) |
| AppShell, Sidebar, Topbar | barre haute + navigation locale | **Décision §7** |
| Card, Table, Badge, Alert, Pagination, EmptyState | existent (phases C) | Adapter aux jetons |
| Toast, Skeleton, ErrorState, Drawer, Tabs | non | **À justifier** au cas par cas |

Principe : **un seul système**. Les 9 enveloppes manuelles, les 3 confirmations et les 8 formulaires « xi » migrent vers le composant commun ; on ne crée pas de composant sans cas réel.

## 5. Priorisation (impact utilisateur × risque)

| Rang | Lot | Impact | Risque |
|---|---|---|---|
| 1 | L0 Fondations (jetons V2, Inter, bordure de champ ≥ 3:1, corps 15 px) | Très fort (toute l'application) | Moyen : changement visuel global, réversible, mesuré avant/après |
| 2 | L1 Composants de formulaire communs + résumé d'erreurs | Fort | Faible |
| 3 | L2 **Prototype** : un formulaire de bout en bout | Validation | Faible |
| 4 | L3 Inscription et connexion (unifier « xi » avec Sérénité) | Fort (première impression) | Moyen : parcours d'acceptation juridique à préserver |
| 5 | L4 Sélecteur Clair / Sombre / Système | Moyen | Faible |
| 6 | L5 Pages juridiques, cookies (si besoin réel), pied de page, réseaux sociaux (5) | Moyen | Faible |
| 7 | L6 Fiche en consultation / modification (lecture seule) | Fort | Moyen : droits |
| 8 | L7 Tableau de bord (données réelles seulement) | Moyen | Moyen |
| 9 | L8 Généralisation par groupes de modules | Fort cumulé | Moyen (volume) |
| 10 | L9 Mesures transverses (accessibilité, performance, navigateurs) | Preuve | Faible |

## 6. Plan de migration par lots (réversibles)

Chaque lot : branche dédiée, tests écrits d'abord, contre-épreuves, suite complète, mesure mobile (`mesure_mobile.py`), captures avant et après (clair et sombre, 390/1 024 px), statut READY → IN_PROGRESS → VERIFIED. Aucun lot ne retire ni n'affaiblit un test.

- **L0 Fondations.** Jetons V2 dans `serenity.css` (clair et sombre), Inter auto-hébergée (4 graisses, licence jointe, comme Poppins), bordure de champ distincte de `line` (contraste ≥ 3:1), échelle d'espacement 4/8, rayons 9/16 px, `data-theme` + `data-theme-preference`. Aucune modification de gabarit. *Critères* : tests de contraste sur les deux palettes, 111 pages sans défilement ni cible < 44 px, captures avant/après.
- **L1 Composants.** Section de formulaire, actions de formulaire, résumé d'erreurs (liste, liens, focus, `role=alert`), champ mot de passe, message de validation avec icône. *Critères* : tests d'accessibilité structurelle (labels, `aria-describedby`, ordre), rendu identique côté données.
- **L2 Prototype.** Proposition : **le mandat de gestion** (`md_reg`) — deux sections, liste de propriétaires, dates, bloc facultatif, mode lecture seule déjà testé, parfait pour éprouver les composants. Présentation de captures et de preuves, **arrêt pour validation**.
- **L3.** Inscription et connexion sur le composant commun (une mise en page à deux colonnes, sans l'illustration sur mobile, intitulés orientés tâche, bascule du mot de passe), en conservant l'acceptation juridique actuelle (preuve, 409, fermeture sans CGU).
- **L4.** Sélecteur de thème (fichier d'initialisation local bloquant, repli si le stockage est inaccessible, synchronisation des onglets, écoute de `prefers-color-scheme` seulement en mode Système).
- **L5.** Page « conditions mises à jour » (nouvelle acceptation, liée au lot « versions suivantes »), préférences de confidentialité **seulement si l'inventaire montre des traceurs non exemptés** (état actuel : session, CSRF et préférence de thème, tous exemptés : pas de bandeau), pied de page institutionnel, cinq réseaux sociaux (hôtes exacts autorisés, variables dans `deploy/`).
- **L6.** Fiche en consultation : texte statique ou champs en lecture seule copiables ; « Modifier » proposé seulement si autorisé ; alerte de modifications non enregistrées ; conflit de modification.
- **L7.** Tableau de bord sur les métriques existantes. Une courbe d'encaissements par mois n'est affichée **que si elle se calcule à partir des règlements réels** (à vérifier) ; aucun delta, objectif ni tendance inventé.
- **L8.** Migration des 9 enveloppes manuelles, des 3 confirmations et des modules, par groupes : location, finance, comptabilité, conformité et documents, travaux, extranet, équipe, compte.
- **L9.** Mesures : accessibilité automatisée (axe ou équivalent) et manuelle, performance avant/après dans le même environnement (sans inventer de données de terrain), Chromium ; Firefox et WebKit signalés non testés s'ils ne sont pas disponibles.

## 7. Décisions à valider avant de coder

1. **Palette et typographie V2 remplacent Sérénité** (vert émeraude, fond blanc cassé, Inter) : oui ? Les pages d'accès « xi » (Poppins) seraient alors unifiées avec l'application et Poppins retirée.
2. **Taille du texte courant : 15 ou 16 px** plutôt que les 14 px de la maquette ?
3. **Structure de l'application** : adopter la **barre latérale** de la maquette (changement de toutes les pages) ou garder la barre haute actuelle et n'appliquer que les jetons, composants et formulaires ?
4. **Bordure des champs** plus contrastée que la maquette (≥ 3:1) : d'accord ?
5. **Prototype** : le mandat de gestion convient-il ?
6. **Hors périmètre confirmé** : pas de sélecteur d'agence, pas de simulation de permissions, pas d'indicateur de tendance inventé, pas de champ « actualités et offres » tant qu'aucun envoi n'existe, pas de bandeau cookies tant qu'aucun traceur non exempté n'existe.
7. **Logo et icônes sociales officiels** : à fournir ; le pictogramme provisoire n'est pas intégré.

## 8. Limites de cet audit

Audit statique et mesures en navigateur Chromium ; pas de test au lecteur d'écran ni sur appareil réel ; les captures « avant » de chaque lot seront prises au démarrage du lot. Les contrastes de la maquette sont calculés sur ses jetons, pas sur ses pixels. Le dossier `XXL-LOCKIMMO_UI_Premium_V2` et le zip restent non suivis par git : ils ne sont pas versionnés.
