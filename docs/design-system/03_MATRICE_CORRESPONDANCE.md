# 03 — Matrice de correspondance et besoins sans icône

Légende **Variante** : `mono` = sprite `currentColor` (suit le thème, à privilégier pour navigation, boutons, statuts) ; `clair`/`sombre` = illustration colorée en `<img>` (tuiles, états vides, hubs ; le thème doit être choisi explicitement). **Taille** en px (grille 24). **Statut** : `À faire` (remplacement direct) ; `À faire – ajout` (aucune icône aujourd'hui) ; `À valider` (sens métier approximatif, décision produit) ; `Sans équivalent` (voir §3) ; `Hors périmètre` (gabarit non rendu).
Aucun identifiant hors des 56 du catalogue n'est utilisé.

## 1. Remplacement des 14 icônes existantes

| Module | Écran | Icône actuelle | Nouvelle icône | Variante | Taille | Statut |
|---|---|---|---|---|---|---|
| Coque | Barre latérale, marque (`_menu_principal.html:3`, `base_acces.html:18`) | `marque` (provisoire, `icones.py:1-4,9`) | Hors catalogue de 56 : le kit fournit `marque.svg` séparé | clair/sombre selon thème | 24 | À valider (logo officiel attendu) |
| Coque | Groupe « Tableau de bord » | `accueil` | `tableau` | mono | 20 | À faire |
| Coque | Groupe « Location » | `location` | `cles` (« Location ») | mono | 20 | À faire |
| Coque | Groupe « Travaux » | `travaux` | `travaux` | mono | 20 | À faire |
| Coque | Groupe « Finance » (Prêts, Comptabilité) | `finance` | `banque` | mono | 20 | À faire (alternative : `comptabilite`) |
| Coque | Groupe « Conformité et documents » | `conformite` | `conformite` | mono | 20 | À faire |
| Coque | Groupe « Analyse » | `analyse` | `analyse` | mono | 20 | À faire |
| Coque | Lien « Mon compte » | `compte` | aucun équivalent « utilisateur » | — | — | Sans équivalent (§3) ; `contact` désigne un carnet de contacts, non retenu |
| Coque | Lien « Équipe » | `equipe` | aucun équivalent « équipe/membres » | — | — | Sans équivalent (§3) |
| Coque | Lien « Aide » | `aide` | `aide` | mono | 20 | À faire |
| Coque | Barre haute mobile, ouvrir le menu (`base_app.html:20`) | `menu` | `menu` | mono | 24 | À faire |
| Coque | Fermer le menu (`_menu_principal.html:5`) | `fermer` | `fermer` | mono | 20 | À faire |
| Coque | Réduire le menu (`_menu_principal.html:4`, rotation `serenity.css:254`) | `reduire` | `retour` (flèche) ; rotation CSS à conserver | mono | 20 | À valider |
| Coque | Recherche globale (`_barre_haute.html:4`) | `recherche` | `rechercher` | mono | 18-20 | À faire |

## 2. Ajouts sur écrans aujourd'hui sans icône

### 2.1 Navigation imbriquée (`core/navigation.py:30-41`) — optionnel, sous-menus actuellement texte seul (`Entree.icone` vide, `:18`)

| Module | Écran | Icône actuelle | Nouvelle icône | Variante | Taille | Statut |
|---|---|---|---|---|---|---|
| Location | Mandats (`index_reg`) | aucune | `signature` (le mandat est un acte à signer) | mono | 20 | À valider |
| Location | Baux (`liste_baux`) | aucune | `bail` | mono | 20 | À faire – ajout |
| Location | Locataires | aucune | `locataire` | mono | 20 | À faire – ajout |
| Location | Biens | aucune | `maison` | mono | 20 | À faire – ajout |
| Location | Types de bail | aucune | `bail` (même icône que Baux, distingué par le libellé) | mono | 20 | À valider |
| Location | Lieux | aucune | `carte` (« Localisation ») | mono | 20 | À valider (lieu = emplacement, à confirmer) |
| Location | Espace propriétaires (`index_EXTRANET`) | aucune | `extranet` | mono | 20 | À faire – ajout |
| Travaux | Travaux / Types de travaux | aucune | `travaux` | mono | 20 | À faire – ajout |
| Finance | Prêts | aucune | `banque` | mono | 20 | À faire – ajout |
| Finance | Comptabilité | aucune | `comptabilite` | mono | 20 | À faire – ajout |
| Conformité et documents | Conformité | aucune | `conformite` | mono | 20 | À faire – ajout |
| Conformité et documents | Documents (GED) | aucune | `dossier` | mono | 20 | À faire – ajout |
| Analyse | Recherche | aucune | `rechercher` | mono | 20 | À faire – ajout |
| Analyse | Qualité des données | aucune | `valider` (contrôle) | mono | 20 | À valider |
| Analyse | Recherches ciblées | aucune | `filtre` | mono | 20 | À valider |
| Analyse | Maintenance | aucune | `reglages` | mono | 20 | À valider |
| Analyse | Tâches | aucune | `agenda` | mono | 20 | À valider |
| Comptabilité (navigation locale, `navigation.py:85-92`) | Classes, Comptes, Types, Journaux, Opérations diverses | aucune | `comptabilite` (écran parent) ; pas d'icône distincte | mono | 16-20 | À valider |
| Comptabilité (navigation locale) | APIs de paiement bancaire | aucune | `paiement` | mono | 20 | À valider |
| Extranet (navigation locale) | Extranets / Inscriptions des propriétaires | aucune | `extranet` / `proprietaire` | mono | 20 | À faire – ajout |

### 2.2 Tableau de bord (`annonces/templates/annonces/index.html`, `annonces/indicateurs.py`)

| Module | Écran / élément | Icône actuelle | Nouvelle icône | Variante | Taille | Statut |
|---|---|---|---|---|---|---|
| Accueil | KPI « Loyers en retard » (`indicateurs.py:56`) | aucune | `impayes` | mono | 24 | À faire – ajout |
| Accueil | KPI « Loyers réglés ce mois-ci » (`:58`) | aucune | `loyer` | mono | 24 | À faire – ajout |
| Accueil | KPI « Biens suivis » (`:78`) | aucune | `maison` | mono | 24 | À faire – ajout |
| Accueil | KPI « Baux en cours » (`:79`) | aucune | `bail` | mono | 24 | À faire – ajout |
| Accueil | KPI « Baux à échéance » (`:80`) | aucune | `agenda` | mono | 24 | À faire – ajout |
| Accueil | KPI « Sinistres ouverts » (`:83`) | aucune | aucun équivalent | — | — | Sans équivalent (§3) |
| Accueil | KPI « Travaux en retard » (`:84`) | aucune | `travaux` | mono | 24 | À faire – ajout |
| Accueil | KPI « Anomalies de données » (`:86`) | aucune | `valider` ou `analyse` | mono | 24 | À valider |
| Accueil | KPI « Biens sans document » (`:88`) | aucune | `dossier` | mono | 24 | À faire – ajout |
| Accueil | Sections « Action requise », « À préparer », « Encaissements », « Documents récents » (`index.html:40,52,~80,~101`) | aucune | `notifications`, `agenda`, `loyer`, `dossier` | mono | 20 | À valider (titres de section) |
| Accueil | Accès rapides (`index.html:114-123`) : mandat, locataire, document, dossier de travaux, échéance de conformité, équipe | aucune | `ajouter` en préfixe commun, ou `signature`/`locataire`/`dossier`/`travaux`/`conformite` | mono | 20 | À valider |
| Accueil | État vide (`index.html:9-18`) | aucune | `immeuble` ou `maison`, en illustration | clair/sombre | 40 | À valider |

### 2.3 Modules : hubs, listes, détails

| Module | Écran | Icône actuelle | Nouvelle icône | Variante | Taille | Statut |
|---|---|---|---|---|---|---|
| Mandats | Hub (`md_reg/.../hub.html:11-30`) : Mandats de gestion / Projets de mandat / Propriétaires | aucune | `signature` / `dossier` / `proprietaire` | clair/sombre | 32 | À valider (mandat) ; `proprietaire` À faire – ajout |
| Mandats | Liste propriétaires (`proprietaires.html`) | aucune | `proprietaire` | mono | 24 | À faire – ajout |
| Location | Baux (`baux.html`, `bail_detail.html`) | aucune | `bail` | mono | 24 | À faire – ajout |
| Location | Locataires (`locataires.html`, `locataire_detail.html`) | aucune | `locataire` | mono | 24 | À faire – ajout |
| Location | Loyers d'un bail (`loyers.html`) ; quittance PDF (`telecharger_quittance`) | aucune | `loyer` ; `quittance` | mono | 24 / 20 | À faire – ajout |
| Location | Relevé et rapprochement des règlements (`releve_reglements.html`, `rapprochement_reglements.html`) | aucune | `paiement` ; `rapprochement` | mono | 24 | À faire – ajout |
| Location | Relances (`relances.html`) | aucune | `impayes` | mono | 24 | À valider |
| Location | Relance par e-mail / PDF (`envoyer_relance_email`, `telecharger_relance`) | aucune | `messages` ; `telecharger` | mono | 20 | À valider |
| Travaux | Hub (`md_travaux/index.html`) | aucune | `travaux` | clair/sombre | 32 | À faire – ajout |
| Finance | Prêts, échéances (`prets/liste.html`, `echeances.html`) | aucune | `banque` ; `agenda` | mono | 24 | À faire – ajout |
| Finance | Grand livre, balance (`grand_livre/*.html`) | aucune | `comptabilite` | mono | 24 | À faire – ajout |
| Conformité | Liste des échéances, détail (`echeances.html`, `echeance_detail.html`) | aucune | `conformite` / `agenda` | mono | 24 | À faire – ajout |
| Conformité | Dossier de preuve (`dossier_preuve_echeance`) | aucune | `dossier` (+ `signature` à valider) | mono | 20 | À valider |
| GED | Hub (`md_GED/.../hub.html:10-18`) : Documents / Classeurs | aucune | `dossier` / `archive` | clair/sombre | 32 | À valider (classeur = `archive` ou `dossier`) |
| GED | Liste documents, téléchargement (`telecharger_docGD`) | aucune | `fichier` ; `telecharger` | mono | 20 | À faire – ajout |
| Extranet | Liste, inscriptions | aucune | `extranet` | mono | 24 | À faire – ajout |
| Compte | Mon compte, Sessions (`sessions_liste.html`) | aucune | `securite` (sessions) | mono | 24 | À valider |
| Équipe | Membres, rôles, invitations | aucune | aucun équivalent | — | — | Sans équivalent (§3) |
| Aide | `accounts/aide.html` | aucune | `aide` | mono | 24 | À faire – ajout |

### 2.4 Composants transverses

| Composant | Fichier | Icône actuelle | Nouvelle icône | Variante | Taille | Statut |
|---|---|---|---|---|---|---|
| Bouton principal d'un formulaire | `actions_formulaire.html:10` | aucune | `valider` (enregistrer) | mono | 20 | À faire – ajout |
| Bouton « Ajouter … » des listes | `etat_vide.html`, en-têtes de listes | aucune | `ajouter` | mono | 20 | À faire – ajout |
| Lien « Modifier » | listes et détails | aucune | `modifier` | mono | 20 | À faire – ajout |
| Action destructrice | `actions_formulaire.html:12`, `confirmation.html` | aucune | `supprimer` | mono | 20 | À faire – ajout |
| Recherche de liste | `recherche_liste.html:6` | aucune | `rechercher` | mono | 20 | À faire – ajout |
| Filtres / tri | `en_tete_triable.html`, `serenity.css:470-471` (`▲▼`) | `▲` `▼` | `filtre` pour les filtres ; le tri garde ▲▼ lié à `aria-sort` | mono | 16 | À valider |
| Retour / Annuler | `actions_formulaire.html:11`, `confirmation.html` | aucune | `retour` | mono | 20 | À faire – ajout |
| Fil d'Ariane | `serenity.css:279` | `›` | `suivant` | mono | 16 | À valider (le `›` suffit) |
| Pagination | `templates/pagination.html:3-5` | texte | `retour` / `suivant` | mono | 20 | À faire – ajout |
| Résumé d'erreurs | `serenity.css:364` | `⚠︎` | aucun équivalent « alerte » dans le catalogue | — | — | Sans équivalent (§3) ; conserver `⚠︎` |
| Messages succès / info / avertissement / erreur | `messages_app.html` | aucune | `valider` pour succès ; autres : pas d'équivalent sûr | mono | 20 | À valider |
| État vide (21 écrans) | `etat_vide.html` | aucune | icône du module (voir §2.3), même variable `icone` | clair/sombre | 40 | À faire – ajout |
| Détail repliable | `serenity.css:325-326` | `▸` `▾` | `voir` | mono | 16 | À valider |
| Pages 402 (abonnement) | `templates/402.html` | aucune | aucun équivalent | — | — | Sans équivalent (§3) |
| Pages 403/403_csrf | `templates/403*.html` | aucune | `securite` | clair/sombre | 40 | À faire – ajout |
| Pages 400/404/500 | `templates/{400,404,500}.html` | aucune | aucun équivalent « erreur » ; `rechercher` plausible pour 404 | — | — | À valider |
| Pages d'accès (connexion, inscription, mot de passe) | `accounts/templates/…` | aucune | `securite` / `contact` | mono | 24 | À valider |
| Gabarits hérités | `reinitialisation-du-mot-de-passe.html`, `code-messages/*` | `<img>` / classes Bootstrap | — | — | — | Hors périmètre |

Notifications : le catalogue contient `notifications` ; l'application n'a pas de centre de notifications (aucune URL), seulement des messages Django (`messages_app.html`). **Ne pas créer de fonction** : `notifications` reste inutilisée.

## 3. Besoins sans icône (fonctions réellement présentes)

Vérifié dans `core/navigation.py`, les `urls.py`, `annonces/indicateurs.py` et les modèles. Aucune icône n'est à créer pour une fonction absente.

| Besoin | Module | Preuve de présence | Remarque |
|---|---|---|---|
| Compte utilisateur / personne | Compte | `navigation.py:43` « Mon compte » | rien de proche dans le catalogue (`contact` = carnet) |
| Équipe, membres, rôles, invitations | Équipe (core) | `navigation.py:43` ; URL `equipe_*` | idem |
| Changer d'agence / agences | Core | URL `mes_agences`, `mes_agences_choisir` ; `navigation.agence` (`navigation.py:55,72`) | `immeuble` trop proche de « bien » |
| Sinistres (KPI) | Travaux | `indicateurs.py:83` ; modèle `FICHE_SINISTRE` (`md_travaux/models.py`) ; pas d'écran dédié (admin seul) | l'icône ne concerne que le KPI |
| Demandes de devis | Travaux | URL `liste_demande_devis`, `add_demande_devis` (`md_travaux/urls.py`) | aucun équivalent « devis » |
| Mandats et projets de mandat | Mandats | URL `liste_mandat`, `liste_projet_mandat`, `transform_projet_mandat_en_mandat` | `signature` est approximatif |
| Lieux | Location | URL `liste_lieux` | `carte` approximatif |
| Types de bail, types de travaux | Location, Travaux | URL `liste_types_bail`, `liste_types_travaux` | variantes de `bail`/`travaux` |
| Prêts immobiliers et échéances de prêt | Finance | URL `list_prets`, `list_echeances` | `banque` suffit |
| Abonnement refusé (page 402) | Abonnements | `templates/402.html` ; middleware `abonnements/middleware.py` | aucun écran de gestion utilisateur (une seule vue de notification de paiement : `paiement_notification`) |
| Alerte / erreur / information (messages) | Transverse | `messages_app.html`, `serenity.css:333-337,364` | catalogue sans icône d'alerte ou d'information |
| Tâches et autonomie (propositions de l'assistant) | Core | URL `taches_liste`, `taches_reglages`, `taches_decider` | `agenda` / `assistant` approximatifs ; `assistant` à valider avec le produit |
| Qualité des données, maintenance | Core | URL `graphe_qualite`, `maintenance_tableau` | `valider`/`reglages` approximatifs |

**Écartés (aucune fonction présente)** : assemblée générale, DPE, indexation (IRL), SEPA : 0 occurrence dans le code applicatif. Assurance : seulement un champ de prêt (`md_finance/models.py:109`), pas d'écran. Dépôt de garantie : seulement un champ (`md_locative/models.py:155`, `md_reg/models.py:76`), pas d'écran. Journal d'audit : modèle `audit/models.py` et admin, aucune URL utilisateur. Abonnements : pas d'écran de gestion. Copropriété (`syndic`), états des lieux (`etat-lieux`) : apps `md_syndic`, `md_etat_lieu` installées (`src/settings.py:79,85`) avec modèles mais **sans URL ni gabarit** : l'icône du kit n'est donc pas utilisée. Annonces : le module `annonces` ne contient que l'accueil (`annonces/urls.py`) : l'icône `annonce` n'est pas utilisée. `energie`, `plan`, `lot`, `porte`, `immeuble` (hors un modèle immeuble sans écran), `charges`, `photo`, `messages`, `automatisation`, `importer`, `historique`, `contact`, `rapport`, `notifications` : sans écran correspondant avéré (non exhaustif : `messages` sert à la relance, voir §2.3).
