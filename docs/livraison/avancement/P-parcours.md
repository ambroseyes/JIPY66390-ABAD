# Lot P-parcours : UX de l'inscription et de l'arrivée dans l'application

Branche `livraison/p-parcours` (départ a909aa0). Statuts : TODO, IN_PROGRESS, BLOCKED, IMPLEMENTED, VERIFIED, DONE, DEFERRED.
Hors périmètre (autres lots) : authentification et identités (liv-auth), responsive global et navigation principale (liv-responsive).

| ID | Exigence | Statut | Preuve (tests/test_parcours_ux.py, tests/test_premiers_pas.py) |
|---|---|---|---|
| P-01 | Choix du type : intitulé, description, usages, icône du kit, bouton | VERIFIED | `ChoixDuTypeTests` : 3 « Principaux usages », 3 icônes `sprite.svg#xxl-…`, un lien par type, SIREN/SIRET nommés, aucun « Lorem » |
| P-02 | Aucune fonctionnalité inventée | VERIFIED (limité) | Les usages cités renvoient à des routes existantes (`test_every_usage_named_on_the_page_has_a_screen_that_exists`) ; « vendeurs » retiré (aucun écran) ; la page dit que le type ne restreint pas le produit |
| P-03 | Type choisi visible dans le formulaire, lien « changer de type » | VERIFIED | `test_the_chosen_type_stays_visible_with_a_link_to_change_it` |
| P-04 | Champs : aide, `inputmode`, `autocomplete`, sections, résumé d'erreurs | VERIFIED | `test_fields_carry_context_help_and_the_right_mobile_keyboard` ; sections et `resume_erreurs` existaient (test_pages_acces, test_migration_l8 verts) |
| P-05 | Force du mot de passe sans JS lourd | IMPLEMENTED | Règles réelles des validateurs en texte (sans JS) + `<meter>` natif révélé par `static/js/mot-de-passe-force.js` (30 lignes). Le script n'est pas exécuté par la suite : seule sa présence et le masquage par défaut sont testés |
| P-06 | CGU non cochée, version et empreinte | VERIFIED | `test_the_cgu_box_stays_unchecked_…` ; test_acceptation_juridique vert |
| P-07 | E-mail déjà utilisé : message explicite, liens connexion et récupération | VERIFIED | `test_a_duplicate_email_is_explained_next_to_the_field_…` (autre casse, trois types). **Défaut corrigé** : l'erreur de doublon vivait dans `UserForm`, dont les erreurs n'étaient jamais affichées ; une adresse déjà prise avec des téléphones différents ré-affichait le formulaire sans aucun message |
| P-08 | « Mauvais identifiants » clair, sans révéler l'existence du compte | VERIFIED | `test_wrong_credentials_never_reveal_…` |
| P-09 | Perte de session | VERIFIED (limité) | `?next=` affiche « Votre session a expiré… ». Le retour à la page demandée après connexion n'existe pas (la vue renvoie toujours à l'accueil) : relève de liv-auth |
| P-10 | Après création : arrivée sur la connexion avec message lisible | VERIFIED | `test_a_successful_signup_lands_on_the_login_page_…` ; l'ancien message contenait du HTML échappé (« &lt;b&gt; ») et renvoyait vers un formulaire d'inscription vide |
| P-11 | Accueil adapté au type : étapes, états vides, complétion du profil | VERIFIED | `annonces/premiers_pas.py` + `SelonLeTypeTests`, `ArriveeApresInscriptionTests`, `EtatsDeLAccueilTests` ; jauge du profil existante (`profils`) réutilisée |
| P-12 | Aucun lien mort à l'accueil | VERIFIED | `test_every_link_of_the_welcome_steps_resolves_for_that_user` : 200/302 hors connexion pour les 3 types |
| P-13 | Un seul `<nav`, aucun style en ligne dans les étapes | VERIFIED | `test_the_welcome_page_adds_no_navigation_…` ; test_navigation vert |

## Décisions à valider
- Après inscription : redirection vers la connexion (et non plus vers le formulaire d'inscription vide).
- Étapes proposées par type (voir `annonces/premiers_pas.py`) : particulier = bien, locataire, document ; professionnel = mandat, bien, locataire ; entreprise = mandat, bien, équipe (si droit de gérer l'équipe). Aucune n'est obligatoire.
- Le bouton « Détails » du choix de type ouvre toujours la fenêtre des CGU (comportement conservé : des tests le figent) ; il ne détaille pas le type. DEFERRED : le remplacer par un vrai détail demande de modifier ces tests.
- Terminologie : « Professionnel » = établissement (SIREN), « Entreprise » = société (SIRET), « Particulier ». Le type ne restreint aucun écran : il règle les champs d'inscription et les premières étapes.

## CSS
Seul fichier touché : `static/css/design-system/acces.css` (feuille existante des pages d'accès), 4 règles pour les cartes du choix de type. Aucune feuille `<link>` ajoutée.
