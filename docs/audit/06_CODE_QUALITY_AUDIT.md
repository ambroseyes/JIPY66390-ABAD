# 06 — Audit de la qualité du code

Date : 24 novembre 2026 · Mission 1 : aucun code modifié. Les mesures ci-dessous viennent d'une **analyse syntaxique** (`ast`) et de commandes lancées dans une copie du dépôt : elles sont **vérifiées [V]**. Gravité : CRITICAL · HIGH · MEDIUM · LOW · INFO.

## 1. Mesures

| Mesure | Valeur | Preuve |
|---|---|---|
| Fichiers Python applicatifs (hors migrations et tests) | 100 | [V] |
| Lignes applicatives | ≈ 5 800 (≈ 8 100 avec migrations et tests) | [V] |
| Classes ; fonctions et méthodes | 178 ; 237 | [V] |
| Fonctions de plus de 50 lignes | **0** | [V] |
| Fichiers de plus de 800 lignes | **1** : `md_cptable/views.py` (880) | [V] |
| Fonctions avec docstring | **8 sur 237 (≈ 3 %)** | [V] |
| Groupes de fonctions au corps quasi identique (≥ 8 lignes) | **6 groupes, 47 fonctions** : `get_model` ×23 (`md_cptable`), `post` ×9 et ×8 (`md_cptable`), ×3 (`accounts`), ×2 (`md_finance`), `get_model` ×2 (`md_extranet`) | [V] |
| Noms de fonctions hors PEP 8 | 3 : `index_GED`, `index_EXTRANET`, `index_TRAVAUX` | [V] |
| Fichiers qui utilisent `logging` | **2** | [V] |
| `except:` nu, `except Exception` avalé | **0** | [V] |
| `print()` de débogage | **1** : `md_travaux/forms.py:27` | [V] |
| `TODO` ou `FIXME` | 0 | [V] |
| Tests : fichiers, tests, lignes | 7 fichiers, **78 tests**, 1 040 lignes (≈ 18 % du code applicatif) | [V] |
| Mesure de couverture | **aucune** | [V] aucune configuration suivie |
| Vulnérabilités connues des dépendances | **aucune** (`pip-audit`) | [V] observé |
| Suite de tests, `check`, migrations | 78 tests OK ; `check` propre ; seule la migration fantôme `auth` 0013 signalée | [V] |

## 2. Constats

| ID | Gravité | Constat | Preuve | Fichier | Impact | Recommandation | Effort | Dépendances |
|---|---|---|---|---|---|---|---|---|
| QL-01 | **HIGH** | **Duplication massive du CRUD** : 47 fonctions dans 6 groupes de clones, dont 23 `get_model` identiques | [V] | `md_cptable/views.py:76,115,176…`, `md_extranet/views.py:141,190` | cause directe de SEC-01 à SEC-03 : une correction de sécurité doit être répétée à la main dans chaque copie | vues génériques à périmètre automatique | 16 à 24 h | mécanisme de périmètre |
| QL-02 | **HIGH** | **Tests inégaux** : 78 tests, mais aucun dédié à `accounts`, `md_cptable` (hors listes), `md_finance`, `md_extranet`, `md_travaux` ; les `tests.py` de chaque application sont des squelettes vides | [V] | `tests/`, `*/tests.py` | les trous de sécurité sont invisibles pour la suite | tests génériques d'isolation et de GET non destructif d'abord ; caractérisation des modules sans test | 5 h puis 4 à 6 h par module | `TEST_STRATEGY.md` |
| QL-03 | MEDIUM | **Aucune mesure de couverture ni intégration continue** ; aucune configuration de qualité (lint, types) | [V] | racine | impossible de savoir ce qui est couvert ou de bloquer une régression | `coverage` sans seuil d'abord, puis CI | 4 h | D4 |
| QL-04 | MEDIUM | **Documentation** : ≈ 3 % de docstrings ; aucun document d'architecture avant cette mission ; **le README déclare que ce dépôt est « remplacé par xxl-lockimmo + xxl-lockimmo-backend »**, ce qui contredit la décision REQ-DEC-09 du 23/11/2026 (Django est la base unique ; FastAPI et Vue sont gelés) | [V] | `README.md:3`, partout | maintenance par tradition orale ; **un nouvel arrivant croirait ce dépôt abandonné** | **corriger le README en premier** (0,5 h) ; docstrings sur les services à l'ouverture de chaque module ; `docs/` tenu à jour | 0,5 h puis continu | — |
| QL-05 | MEDIUM | **Journalisation absente** : 2 fichiers utilisent `logging`, aucun `LOGGING` configuré | [V] | `src/settings.py` | pas de diagnostic ni d'audit technique | configuration, niveaux, contexte de requête sans donnée personnelle | 3 h | — |
| QL-06 | MEDIUM | **Règles métier dupliquées** : contrôle de dates (deux versions, une fragile), notion d'échéance (deux endroits), `username = email` (trois vues) | [R] | `md_reg/forms.py`, `md_travaux/forms.py`, `annonces/home.py`, `md_reg/views.py`, `accounts/views.py` | divergences futures | couche `services` | 4 h | — |
| QL-07 | MEDIUM | **Défauts à effet d'erreur** : `clean_date_fin` lit `cleaned_data["date_deb"]` sans `.get` (`KeyError` si la date de début est invalide) ; `print()` de débogage ; `__str__` qui référencent des attributs inexistants | [V] `KeyError` et `print` ; [R] `__str__` | `md_travaux/forms.py:24-31`, `md_travaux/models.py:167,502`, `md_locative/models.py:165` | erreurs 500 | corriger avec un test de non-régression chacun | 2 h | — |
| QL-08 | LOW | **`md_cptable/views.py` : 880 lignes** | [V] | `md_cptable/views.py` | lisibilité | se résout avec QL-01 | 4 h | QL-01 |
| QL-09 | LOW | **Noms** : 3 fonctions hors PEP 8 ; vocabulaire `FICHE_*` dans les modèles ; fautes persistées dans des colonnes (`desigantion`, `sinsitre`) | [V] fonctions, [R] colonnes | `md_GED/views.py`, `md_extranet/views.py`, `md_travaux/views.py`, `md_travaux/models.py` | lisibilité | renommer les fonctions ; `RenameField` pour les colonnes ; **ne pas renommer** les modèles `FICHE_*` (coût disproportionné) | 2 h + 4 h | — |
| QL-10 | LOW | **Code mort** : classes `*DemandeDevis` jamais routées, gabarits orphelins, imports inutilisés (`unique`, `choices`, `slugify`, `MinValueValidator`) | [R] | `md_travaux/views.py:124-220`, divers | bruit | retirer **après** analyse d'impact | 2 h | — |
| QL-11 | INFO | **Points solides** : aucune fonction de plus de 50 lignes ; aucun `except` nu ; aucune dépendance vulnérable connue ; tests d'isolation, GED, mandats et contrastes bien conçus | [V] | — | — | conserver, prendre pour modèle | — | — |

## 3. Dette technique

Le détail chiffré est dans `docs/TECHNICAL_DEBT.md` (D1 à D15). Le plus gros levier est **QL-01** : un mécanisme unique d'accès aux données retire d'un coup la cause de la plupart des trous de sécurité et réduit le volume de code.

## 4. Ce qui n'a pas été mesuré

Couverture des tests (aucun outil configuré), complexité cyclomatique (non calculée), performance sous charge, qualité de chaque gabarit.
