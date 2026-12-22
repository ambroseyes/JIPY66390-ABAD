# Écarts entre le dossier de conception v2 et le dépôt mesuré

Date : 22/12/2026 · Branche `livraison/v2-premium` · dépôt mesuré à `0b4d8d9` · dossier rédigé « au commit `4de350a` » (`00_INDEX.md`).

Règle : chaque chiffre du dossier est repris tel quel, puis mesuré sur le dépôt par une commande écrite ici. Un chiffre que je n'ai pas pu mesurer est marqué « non mesuré ». Aucun chiffre n'est estimé. Les mesures sont faites sur le code suivi par Git (`git ls-files` / `git ls-tree`), hors kit `XXL-LOCKIMMO_UI_Premium_V2/`, sauf mention contraire. Pour séparer « le dossier a mal compté » de « le dépôt a changé », chaque mesure a aussi été faite sur `4de350a` (extrait par `git archive`).

Le dossier pose une précision utile : ses chiffres de tests (3 830, 7 échecs) viennent du diagnostic du 22/12 sur `4446f45`, pas de `4de350a` (`01_SYNTHESE_ET_ECARTS.md` §1).

## 1. Tableau « chiffre du dossier / chiffre mesuré / commande »

`PY` = `.venv/bin/python -I` avec `PYTHONDONTWRITEBYTECODE=1 DJANGO_DEBUG=true` ; `django.setup()` sur `src.settings`.

| Indicateur | Dossier | Mesuré à `0b4d8d9` | Mesuré à `4de350a` | Commande | Verdict |
|---|---|---|---|---|---|
| Applications Django locales | 19 | **19** | 19 | `settings.INSTALLED_APPS` : 27 entrées, dont 19 dossiers de premier niveau du dépôt (`apps.get_app_configs()` filtré sur les dossiers présents) | identique |
| Modèles concrets | 102 | **102** | 102 | `sum(len(list(a.get_models())) for a in <19 apps>)` | identique |
| Modèles abstraits | 4 | **4** | non mesuré séparément | `grep -c 'abstract *= *True'` sur les `models*.py` des 19 apps | identique |
| Clés étrangères | 166 | **166** | — | `grep -o 'ForeignKey('` sur les `models*.py` des 19 apps hors migrations | identique (méthode : appels littéraux) |
| Clés 1-1 | 17 | **17** | — | idem, `OneToOneField(` | identique |
| Many-to-many | 6 | **6** | — | idem, `ManyToManyField(` | identique |
| `UniqueConstraint` | 61 | **61** | — | idem ; confirmé par introspection (`m._meta.constraints`) | identique |
| `CheckConstraint` | 37 | **37** | — | idem ; confirmé par introspection | identique |
| Migrations | 113 | **113** | 113 | `*/migrations/*.py` hors `__init__.py`, 19 apps | identique |
| Routes applicatives (hors admin) | 223 | **231** par résolution (`get_resolver()` parcouru, préfixe `admin/` exclu) ; **224–225** par comptage textuel de `path(` hors `include(` dans les `urls*.py` | 231 / 225 | parcours de `URLResolver` ; `grep -E '^\s*(re_)?path\(' */urls.py src/urls.py \| grep -vc include(` | écart de méthode, **pas** d'évolution (même valeur à `4de350a`) ; 223 non reproduit exactement |
| Gabarits HTML | 254 | **192** dans les 19 apps + `templates/` ; **196** suivis hors kit UI ; **203** avec le kit `XXL-LOCKIMMO_UI_Premium_V2/` | 192 / 196 / 203 | `find <apps> templates -name '*.html'` ; `git ls-files '*.html'` | 254 **non reproduit** ; `docs/transformation/06_UX_UI_AUDIT.md` ligne 66 donne 192 |
| Fichiers de test `test_*.py` | 461 | **234** suivis (`tests/` : 244 `.py` au total ; hors `tests/`, le reste est dans les apps) | 231 | `git ls-files \| grep -c 'test_[^/]*\.py$'` | 461 **non reproduit** ; cause non établie |
| Lignes de Python applicatif | ≈ 27 877 | **26 837** (apps + `src/`, hors migrations et tests) ; **28 549** (tous `.py` suivis hors tests, migrations et kit UI, scripts inclus) | 26 720 / 28 432 | `git ls-tree` + `xargs cat \| wc -l` selon le filtre indiqué | 27 877 **non reproduit** (la définition du périmètre n'est pas écrite dans le dossier) ; écart propre à l'évolution : +117 lignes entre `4de350a` et `0b4d8d9` |
| Fichiers Python applicatifs | ≈ 375 (`01` §4) | **353** (apps + `src/`) ; **381** (tous `.py` hors tests/migrations/kit) | 351 / 379 | idem | non reproduit à l'identique ; l'ordre de grandeur est compatible avec la seconde définition |
| Méthodes `def test…` dans `test_*.py` | non donné | **3 715** | 3 686 | `grep -c '^\s*def test'` sur chaque `test_*.py` suivi, somme | +29 = 6 + 11 + 12, soit les trois nouveaux fichiers de test |
| Tests exécutés par la suite | 3 830, 7 échecs, 24 ignorés (suite sur `4446f45`) | **non mesuré** : la suite n'a pas été lancée (consigne) | non mesuré | — | voir §2 |
| Classes de `md_locative` | 24 | **23** modèles concrets | 23 | `apps.get_app_config('md_locative').get_models()` | écart de 1 : « classes » du dossier peut inclure une classe non concrète ; non établi |
| Classes de `md_etat_lieu` | 8 | **8** | 8 | idem | identique |
| Routes de `md_locative` | 56 | **56** | 56 | `grep -hE '^\s*(re_)?path\(' md_locative/urls.py \| grep -vc include` | identique |
| Routes de `md_etat_lieu` | 7 | **7** | 7 | idem | identique |
| Longueur de `md_cptable/views.py` | 1 021 lignes | **1 021** | — | `wc -l md_cptable/views.py` | identique |
| Longueur de `md_locative/views.py` | 675 lignes | **675** | — | `wc -l md_locative/views.py` | identique |
| `cle_privee` en clair | `FICHE_PAIEMENT_CARTE_BANCAIRE.cle_privee` | **présent** : `md_cptable/models.py:115`, `CharField(max_length=200)` | — | `grep -n cle_privee md_cptable/models.py` | inchangé entre `4de350a` et `0b4d8d9` (ligne 115 aux deux) ; `docs/transformation/` cite `:113`, numéro de ligne différent, non rapproché |
| `DATABASES` lu dans l'environnement | oui (« réalisé ») | **oui** : `DATABASES = {'default': database_from_env(DEBUG, BASE_DIR)}` (`src/settings.py:194`) | — | `grep -n DATABASES src/settings.py` | identique |
| Tests PostgreSQL | « recette à prouver » | **non mesuré** (aucune exécution PostgreSQL ; aucune dans cette mission) | — | — | inchangé selon `docs/transformation/MASTER_PROGRESS.md` §1.3 |
| Couverture de tests | non donnée | **non mesuré** | — | — | — |

## 2. Évolution des tests : ce qui est mesuré, ce qui est cité

| Source | Commit | Tests | Échecs | Ignorés | Nature |
|---|---|---|---|---|---|
| Dossier v2 | `4446f45` | 3 830 | 7 | 24 | cité par le dossier ; cause : 6 `test_siret` (cache partagé), 1 `test_feuilles_de_style` (`docs/livraison/AVANCEMENT.md`) |
| `docs/transformation/MASTER_PROGRESS.md` §1.3 | `4695b5d` | 3 853 | 0 | 24 | cité, journal non versionné |
| Même fichier, mise à jour après déploiement | `8d04ef7` | 3 878 | 0 | 24 | cité, SQLite |
| Chiffre communiqué pour cette mission | `0b4d8d9` (ou proche) | 3 904 | — | — | **communiqué par le chef, non retrouvé dans un document du dépôt ni mesuré par moi** |
| Mesure propre (comptage de `def test…`) | `0b4d8d9` | 3 715 méthodes | — | — | statique, ne remplace pas le compte du lanceur (sous-tests, héritage, mixins) |

Rapprochement : de `4de350a` à `0b4d8d9`, trois fichiers de test sont ajoutés (`tests/test_journal_gunicorn.py` 12 méthodes, `tests/test_filtre_journal_chemin.py` 11, `tests/test_connexion_egalisation_duree.py` 6), soit +29 méthodes. L'écart 3 878 → 3 904 annoncé est de +26 ; il n'est pas rapproché des +29 (le compte du lanceur ne se déduit pas d'un `grep`). **Non établi.**

Le passage de 3 830 à ~3 900 s'explique par les corrections et gardes ajoutées le 22/12/2026 : `28c5501`/`4a0292b` (isolation du cache, 7 tests), `50f2ec1` (durée d'inscription, 4), `eb82226` (`.dockerignore`, 1), `fad63cf` (gabarits, 3 + 2), puis le lot journaux et connexion ci-dessous (source : `docs/transformation/MASTER_PROGRESS.md` §1.3 pour les quatre premiers). Le détail par commit n'a pas été recompté ici.

## 3. Ce qui a changé dans le dépôt depuis `4de350a`

`git log --oneline 4de350a..HEAD` : 6 commits ; `git diff --stat 4de350a HEAD` : 9 fichiers, +451 / −6.

| Commit | Objet | Fichiers |
|---|---|---|
| `b94a5bb` (merge `7c726e1`) | masquer les jetons du chemin dans le journal d'accès gunicorn (SEC-06) | `src/journal_gunicorn.py` (nouveau), `Dockerfile`, `Procfile`, `tests/test_journal_gunicorn.py` |
| `dff9ab8` | masquer les jetons du chemin dans le journal `django.request` (SEC-06) | `src/masquage_chemin.py` (nouveau), `src/settings.py`, `tests/test_filtre_journal_chemin.py` |
| `0b4d8d9` | masquer les jetons dans les champs additionnels du journal JSON (SEC-06) | `src/masquage_chemin.py`, `tests/test_filtre_journal_chemin.py` |
| `1cb9b53` (merge `167b42f`) | égaliser le coût des échecs de connexion (SEC-03, durée) | `accounts/authentication.py`, `tests/test_connexion_egalisation_duree.py` (nouveau) |

**Correction de la liste donnée en consigne.** `src/middleware_en_tetes.py` (commit `2d9650f`) et `scripts/e2e/` (4 fichiers : `lancer.py`, `mesures.py`, `parcours.py`, `rapport.py`, commit `11dd96a`) existent **déjà à `4de350a`** : ils précèdent le dossier, qui ne les mentionne pas. Seuls `src/journal_gunicorn.py` et `src/masquage_chemin.py` sont postérieurs à `4de350a`. Le dossier est donc en retard de deux changements qui lui étaient antérieurs (en-têtes de sécurité, E2E) en plus des six commits ci-dessus.

## 4. Écarts constatés et cause

| # | Écart | Cause | Effet sur le dossier |
|---|---|---|---|
| E1 | Tests : 3 830 (dossier) → 3 853 → 3 878 → 3 904 (communiqué) | corrections et tests ajoutés le 22/12/2026 ; le dossier cite la suite de `4446f45` | `01` §1 et §5 point 1 (« suite non verte ») sont périmés : la suite est rapportée verte (0 échec) sur `4695b5d` et `8d04ef7`, SQLite seulement. R3 / AM-2 : voir le rapprochement |
| E2 | Routes : 223 (dossier) / 231 (résolution) / 225 (texte) | méthode de comptage ; valeur identique à `4de350a` | aucun changement de périmètre ; le dossier doit être lu « ≈ 223–231 selon la méthode » |
| E3 | Gabarits : 254 (dossier) / 192 (apps + `templates/`) | périmètre du comptage non écrit dans le dossier ; `06_UX_UI_AUDIT.md` mesure 192 | 254 à ne plus citer |
| E4 | Fichiers de test : 461 (dossier) / 234 | périmètre non écrit ; cause non établie | 461 à ne plus citer |
| E5 | Lignes applicatives : ≈ 27 877 / 26 837 ou 28 549 | définition du périmètre non écrite ; +117 lignes depuis `4de350a` | l'ordre de grandeur « ≈ 27 000–28 500 » tient ; ne pas citer 27 877 comme exact |
| E6 | Journaux : le dossier AM-8 / DT12 décrit des « logs console non structurés » et R9 des en-têtes absents | `src/middleware_en_tetes.py` (`2d9650f`) ajoute CSP en rapport seul, `Permissions-Policy`, `Cache-Control: no-store` ; `src/journal_gunicorn.py` et `src/masquage_chemin.py` masquent les jetons des chemins | R9, AM-4, AM-8, DT12 partiellement dépassés (HSTS reste à `0`, `deploy/local/docker-compose.yml:61`) |
| E7 | Connexion : SEC-03 (énumération par la durée de connexion) | `1cb9b53` égalise le coût des échecs | absent du dossier (pas un de ses registres) ; voir le rapprochement |
| E8 | E2E : le dossier ne mentionne aucun test navigateur | `scripts/e2e/` (Playwright, hors découverte par défaut, `11dd96a`) et `docs/transformation/E2E_RESULTATS.md` (exécution du 22/12/2026) | la colonne « Testé » de `15` §1 ne tient pas compte de cette exécution |

## 5. Ce que je n'ai pas pu mesurer

- Le nombre de tests exécutés par la suite (consigne : ne pas la lancer) ; 3 904 est communiqué, non vérifié.
- La couverture de code.
- Toute exécution sous PostgreSQL (19 tests de concurrence, migrations depuis une base vide).
- Les valeurs 254 (gabarits), 461 (fichiers de test), 27 877 (lignes) et 223 (routes) à l'identique : seules des valeurs voisines, avec leur définition, sont données.
- L'état du serveur 192.168.88.148 (hors périmètre ; consulter `docs/livraison/AVANCEMENT.md`).
