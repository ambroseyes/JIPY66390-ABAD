> **Historique (bandeau ajouté le 22/12/2026).** Document historique, ne pas utiliser pour l'état du code. Mesures au 22/12/2026 (commit `0b4d8d9`) : « SQLite en dur » est périmé (`DATABASES = {'default': database_from_env(...)}`, `src/settings.py:194`) ; « aucune notion d'organisation, d'agence ou d'équipe » est périmé (`core.Organisation` et `core.Membre` existent) ; « 142 `.py`, ≈ 5 800 lignes de Python applicatif » contre 353 fichiers et 26 837 lignes (apps + `src/`, hors migrations et tests) ; « 78 tests, 7 fichiers » contre 234 fichiers `test_*.py` et 3 715 méthodes `def test…` ; `md_locative` et `md_etat_lieu` « SQUELETTE, aucun écran » contre 23 modèles et 56 routes, 8 modèles et 7 routes. Référence à jour : `docs/conception_v2/` (dossier de conception v2, décrit `4de350a`, écarts mesurés dans `docs/conception_v2/ECARTS_DEPUIS_LE_DOSSIER.md`) et `docs/transformation/01_ARCHITECTURE_AS_IS.md`.

# ARCHITECTURE_AS_IS — état réel de JIPY66390-ABAD

Date : 24 novembre 2026 · Branche d'analyse : `docs/transformation-analysis` (aucune ligne de code modifiée).
Statuts : CONFIRMÉ PAR LE CODE · OBSERVÉ À L'EXÉCUTION · DÉDUIT · À VÉRIFIER.
Preuves : **[V]** vérifié par commande ou exécution lors de cette analyse ; **[R]** relevé par relecture de code (lecture seule), non revérifié.

## 1. Stack réelle

| Élément | Constat | Preuve |
|---|---|---|
| Langage / framework | Python ≥ 3.12, **Django 6.1.3** (rendu côté serveur, pas de SPA) | [V] `pyproject.toml`, `requirements.txt`, exécuté sous Python 3.12.12 |
| Paquets | Pillow 13.0.0, django-phonenumber-field 9.0.0, django-widget-tweaks 1.6.0, django-templated-mail 1.1.1 ; épinglés par `uv.lock` et `requirements.txt` (export uv) | [V] |
| Base de données | **SQLite en dur** (aucune variable d'environnement pour la changer) ; `db.sqlite3` est créé à l'exécution et ignoré par Git | [R] + [V] fichier créé |
| E-mail | SMTP `smtp.gmail.com` en dur ; identifiants lus dans l'environnement ; pas de `DEFAULT_FROM_EMAIL` | [R] |
| Fichiers | GED : stockage privé hors `MEDIA_ROOT` (`PRIVATE_MEDIA_ROOT`) ; images de `md_travaux` et logo extranet : `MEDIA_ROOT` public | [R] |
| Exploitation | **Aucun** Dockerfile, CI, hook, configuration de couverture suivis par Git ; pas de sauvegarde ; pas de `LOGGING` | [V] + `ENGINEERING_REFERENCE.md` §9 |

## 2. Volumétrie [V]

797 fichiers suivis (350 SVG, 142 `.py`, 108 PNG, 80 HTML, 61 CSS, 19 JS), ≈ 5 800 lignes de Python applicatif (≈ 8 100 avec migrations et tests), 28 commits, 3 identités d'auteur, branches `master` et `chore/security-and-deps` (PR n° 1, 2 et 3 fusionnées).

## 3. Cartographie des applications

| Application | Lignes `.py` [V] | Modèles [R] | Routée dans `src/urls.py` [R] | Statut | Tests propres |
|---|---|---|---|---|---|
| `accounts` | 1 143 | 5 (3 profils, `Module`, `ConditionUser`) | oui | COMPLET pour l'authentification | aucun |
| `annonces` (accueil) | 195 | 0 | oui | COMPLET (tableau de bord d'échéances) | `test_home.py` (14) |
| `md_reg` (mandats) | 606 | 2 | oui | COMPLET | `test_mandats.py` (25) |
| `md_GED` | 568 | 3 | oui | COMPLET | `test_ged.py` (23) |
| `md_cptable` | 1 322 | 6 | oui | PARTIEL : CRUD complet, aucune écriture comptable | isolation des listes seulement |
| `md_finance` (prêts) | 514 | 2 | oui | PARTIEL : CRUD, aucun calcul d'amortissement | aucun |
| `md_extranet` | 451 | 1 (+3 dans `md_locative`) | oui | **CASSÉ** sur l'inscription (cf. §6) | aucun |
| `md_travaux` | 1 431 | 15 | oui | SQUELETTE hors « dossier travaux » (14 modèles sans vue) | aucun |
| `md_locative` | 355 | 12 | **non** | SQUELETTE : modèles seuls, aucun écran | aucun |
| `md_etat_lieu` | 151 | 4 | **non** | SQUELETTE | aucun |
| `md_syndic` | 67 | 2 | **non** | SQUELETTE | aucun |
| `md_transaction` | 20 | 0 | **non** | VIDE | aucun |
| `src` (config) | 235 | — | — | — | — |
| `tests/` | 1 040 | — | — | 78 tests, 7 fichiers | — |

## 4. Propriété des données et isolation

- Il n'existe **aucune notion d'organisation, d'agence ou d'équipe** : un compte égale une personne. Chaque fiche porte une clé étrangère `user`, ou la déduit d'un parent (`md_cptable` : `classe_comptable__user`). Locataire, bien, immeuble, bail, copropriété, fournisseur n'ont **aucune propriété** (un simple `name`). [R]
- Les listes sont filtrées par compte : **0** `objects.all()` restant dans le code applicatif, 38 filtres par `user`. [V]
- Les **formulaires** ne restreignent les clés étrangères au compte que dans `md_reg` et `md_GED` ; `md_cptable`, `md_finance`, `md_travaux` et `md_extranet` listent les objets de tous les comptes. [V]
- Unicités par compte (contrainte) : seulement `md_GED`, `md_locative`, `md_reg`. Unicités **globales** (`unique=True`) : `md_travaux` 7, `md_cptable` 6, `md_extranet` 5, `md_finance` 3, `md_GED` 1 (et 16 dans `accounts`, plausibles pour des identifiants de profil). [V]
- Utilisateur : `auth.User` standard, avec l'unicité de l'e-mail obtenue en modifiant le champ à l'import (`accounts/models.py:11`) ; aucune contrainte en base ne l'applique, et c'est la cause de la migration « fantôme » `auth` 0013 (cf. §8). [V] texte, [DÉDUIT] pour la base

## 5. Couches et conception

- Vues en classes (`View` + mixins) ; **le CRUD est recopié** dans une vingtaine de classes (`md_cptable`, `md_finance`, `md_extranet`, `md_travaux`). Aucune couche service ; les règles métier vivent dans les vues et les formulaires. [R]
- `accounts/utility/request_context.py` fournit un contexte par instance de vue (le contexte partagé entre requêtes, source de fuites, est corrigé). [R]
- **Deux familles de gabarits** : le gabarit commun `templates/base_app.html` (nouveau thème « Quiet Workspace », charte « Serenity ») pour `accounts`, `annonces`, `md_GED`, `md_reg` ; un `base_*.html` propre à chaque ancien module. Deux mécanismes de messages en parallèle (`messages.html`, `messages_app.html`). [R]
- Fichier le plus long : `md_cptable/views.py`, 879 lignes, au-dessus du plafond souple de 800. [V]

## 6. Dépendances entre applications [R]

`annonces → md_finance, md_GED, md_reg, md_travaux` · `md_reg → md_locative` · `md_GED → md_locative, md_syndic, md_reg` · `md_cptable → accounts, md_locative` · `md_finance → md_cptable, md_locative, md_syndic` · `md_travaux → md_locative, md_syndic` · `md_etat_lieu → md_locative` · `md_extranet → md_locative, accounts` · `md_locative → md_extranet` (modèles). Presque tout dépend de `md_locative`, application **sans écran**. Le couple `md_locative` ↔ `md_extranet` est un cycle fragile entre couches.

## 7. Règles métier dupliquées [R]

1. Contrôle `date_fin ≥ date_deb` : `md_reg/forms.py` et `md_travaux/forms.py` (cette version indexe `cleaned_data` sans `.get` et contient un `print()` de débogage, `md_travaux/forms.py:27` [V]).
2. Notion d'échéance dépassée ou à venir : `annonces/home.py` et `md_reg/views.py`, sans source unique.
3. Même repli « `username = email` » dans trois vues d'inscription.
4. Deux couches de styles de formulaires et de messages.

## 8. Observations à l'exécution [V] (copie jetable hors du dépôt, environnement vide)

| Commande | Résultat |
|---|---|
| `manage.py check` | aucun problème |
| `manage.py makemigrations --check --dry-run` | une seule migration signalée : `auth` 0013 (champs `email` et `password`), la migration « fantôme » déjà connue (D4 de `MODERNISATION-code-propositions.md`) |
| `manage.py check --deploy` (DEBUG=false) | un seul avertissement réel : `security.W004` (HSTS à 0) ; `W009` venait de la clé factice de l'essai |
| `manage.py test tests` | **78 tests, OK**, 5,6 s |

## 9. Corrections aux audits précédents (état actuel contre `DISCOVERY` et `AUDIT-01`)

| Ancien constat | État actuel |
|---|---|
| « Aucun test automatisé » | **78 tests** [V] |
| Fuite entre comptes, `objects.all()` à 12 endroits | **0** `objects.all()` ; listes filtrées [V]. Reste la fuite par **formulaires** (§4) |
| `csrf_exempt` sur le login | aucun `csrf_exempt` dans le code [V, `test_csrf.py`] |
| `except:` nus qui avalent les erreurs | **0** [V] |
| Secrets dans le code | retirés ; **restent dans l'historique** (`AUDIT-01` §4, action humaine REQ-DEC-18) |
| Suppressions en GET | corrigées pour `md_reg` et `md_GED` seulement : **11** vues restent [V] |

## 10. Limites de l'analyse

Aucun navigateur n'a été ouvert (rendu, mobile, accessibilité non vérifiés). Les URL à paramètres, l'envoi réel d'e-mails, les performances sous charge, la sauvegarde et l'hébergement ne sont pas couverts. Les migrations récentes (`md_GED` 0002 et 0003, `md_locative` 0002, `md_reg` 0004) n'ont pas été relues ligne à ligne : leur gestion des lignes existantes sans `user` est **À VÉRIFIER**.
