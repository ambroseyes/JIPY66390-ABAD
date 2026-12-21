# 11 — Non-régression

Date : 2026-12-21. Branche `ui/docs` (HEAD de la mesure : `fe4a67c`, plus ce document). Base de comparaison : `2dde0c0`. Rien n'est poussé ni déployé.

## 1. Méthode

1. Le chantier a été livré par lots, chacun fusionné par un commit de fusion distinct (§5), pour pouvoir être retiré isolément.
2. Chaque lot est vérifié par les tests du dépôt, qui lisent HTML, CSS et JS sous forme de texte et rendent les gabarits avec le client de test Django. **Aucun navigateur n'est impliqué** : la non-régression visuelle n'est pas couverte (voir `10_TESTS_VISUELS.md`, à venir).
3. Les tests existants qui encodaient l'ancienne interface (`ICONES`, `<svg class="icone"`, noms de groupes) ont été adaptés plutôt que supprimés : commits `33fda69`, `fcb30ae`, `211a4ea`.
4. Gardes automatiques déjà présentes dans le dépôt et qui bloqueraient une dérive : `tests/test_feuilles_de_style.py` (aucune feuille, script, image ou police orpheline ; toute référence `{% static '…' %}` littérale existe encore ; toute `url()` locale des feuilles servies existe encore) et `tests/test_migration_*.py` (les gabarits migrés ne citent plus Bootstrap/Font Awesome).

## 2. Résultat de la suite complète

Commande exécutée le 2026-12-21 dans le worktree `ui-docs`, avec le venv du dépôt principal :

```
DJANGO_DEBUG=true python manage.py test
```

Résultat réel : `Ran 3057 tests in 399.965s` — `OK (skipped=19)` — `System check identified no issues (0 silenced)`. Cela confirme le chiffre de `12_RAPPORT_FINAL.md` (3057 OK, 19 ignorés).

Observation à ne pas masquer : la même suite lancée avec `--parallel 4` s'est interrompue par `TypeError: cannot pickle 'traceback' object` (51 s). Cette erreur est celle de l'exécuteur parallèle de Django lorsqu'un test échoue ou lève dans un sous-processus ; la cause n'a pas été identifiée (non vérifié), et la même suite lancée en série réussit. Les journaux d'erreur affichés pendant l'exécution réussie (Redis injoignable, `/readyz/` en 503, lecture de fichier interrompue) sont des cas simulés par des tests qui passent.

Les 19 tests ignorés n'ont pas été examinés un à un (non vérifié).

## 3. Tests ajoutés ou adaptés par ce chantier

Plage `git diff --stat 2dde0c0..HEAD -- tests` : 10 fichiers, 274 insertions, 20 suppressions.

**Ajoutés**
- `tests/test_xxl_icons.py` — 20 tests (`grep -c "def test"`), 3 classes : `CatalogueIconesTests` (identifiants uniques, trois variantes servies, sprite local sans ressource distante, aucun SVG avec police/script/image, taille du catalogue, alias `lieux`→`carte`, anciens identifiants gardés, navigation limitée au catalogue), `ComposantIconeTests`, `BaliseXxlIconTests` (rendu mono décoratif, icône seule nommée, erreur explicite en test, silence en production, validation de taille et de variante, inclusion du kit, CSS dédié).
- `tests/test_charte_contrastes.py` — 11 tests : paires de texte AA dans les deux thèmes, contour de champ et focus à 3:1, jade sans texte blanc, jetons de marque, typographie (pile Inter, aucune police distante, corps ≥ 16 px, graisses).

**Adaptés** (modifiés, pas créés) : `tests/test_coque_v2.py`, `tests/test_design_tokens.py`, `tests/test_feuilles_de_style.py` (garde sur `xxl-icons`), `tests/test_acces_l3.py`, `tests/test_home.py`, `tests/test_independent_review_fixes.py`, `tests/test_migration_comptes.py`, `tests/support_coque.py`.

**Non modifié par ce chantier mais exécuté dans la suite** : `tests/test_reprise_sur_base_peuplee.py` (1 test, `test_the_whole_backfill_on_a_populated_database`, absent de `git diff 2dde0c0..HEAD`). Il sert de preuve que la reprise de données sur base peuplée n'est pas affectée ; il n'a pas été écrit pour ce chantier.

**Non couverts** : aucun test dédié aux noms accessibles uniques des actions de lignes, aux cibles de 44 px de `action-ligne`, aux blocs `prefers-reduced-motion` de `serenity.css` et `tableau.css` (voir `08_ACCESSIBILITE.md`).

## 4. Garanties, et leur limite exacte

Vérifié sur `git diff --name-only 2dde0c0..HEAD` (297 fichiers, 2 422 insertions, 367 suppressions) :
- **Aucune migration** : 0 fichier dont le chemin contient `migrations`.
- **Aucune route** : aucun fichier `urls*.py` modifié. Dans `core/navigation.py`, seuls les identifiants d'icône changent ; les `url_name` sont inchangés (lecture du diff).
- **Aucune permission** : aucun fichier `permissions`/`roles` modifié ; le seul gabarit « roles » touché est `core/templates/core/equipe_roles.html` (3 lignes).
- **Python hors tests modifié — à connaître** : `annonces/templatetags/tableau_icones.py` (nouveau), `core/icones.py`, `core/navigation.py`, `core/templatetags/navigation.py`, `core/templatetags/xxl_icons.py` (nouveau) et **`core/agence_active.py`**. Ce dernier (commit `211a4ea`) ajoute une sous-requête `nb_agences` à `adhesion_courante` pour afficher le changement d'agence : c'est un changement de requête SQL (une colonne calculée), pas de droit, mais c'est la seule modification qui touche la résolution de l'agence active. Elle est couverte par la suite complète ; sa performance sous charge est non vérifiée.
- **Dépendances** : seul `fe4a67c` modifie `pyproject.toml` et `uv.lock` (Playwright, développement).

Ce que ces garanties ne disent pas : aucun contrôle de rendu, de responsive ni de lecteur d'écran.

## 5. Retour arrière

Chaque lot est un commit de fusion ; on l'annule avec `git revert -m 1 <fusion>` (le parent 1 est la branche d'accueil). Commande de recensement : `git log --merges --oneline 2dde0c0..HEAD`. Résultat du 2026-12-21 :

```
7979f1e merge: icones et interactions de la coque
f894727 merge: icones travaux, finance, conformite, documents
0465c41 merge: icones des listes et etats vides
f8bdccc merge: icones du tableau de bord
23be549 merge: audit iconographique
c9fee70 merge: icones Facades 2.0
3c581d1 merge: ui/vues-agences
8bf527b merge: worktree-agent-a09e597ad86ad96d4
a4e1474 merge: worktree-agent-ad22334a2670a9411
9a1bd1f Merge pull request #88 from ambroseyes/fix/login-button-and-lint
9b08584 Merge pull request #87 …
71f0d8a Merge pull request #86 …
c0cb4cc Merge pull request #85 …
c8cab99 Merge pull request #83 …
```

- Les neuf premières fusions appartiennent au chantier d'interface. Les cinq « Merge pull request » (#83, #85–#88, dates du 7 au 21 décembre) sont des fusions de PR GitHub de la branche `fix/login-button-and-lint` : ne **pas** les annuler dans le cadre de ce chantier (leur contenu n'a pas été examiné : non vérifié).
- Ordre : annuler de la plus récente à la plus ancienne ; certains lots dépendent d'un lot antérieur (`7979f1e` suppose `c9fee70`, qui apporte la balise `xxl_icon`). Un `git revert -m 1` en conflit n'a pas été essayé (non vérifié).
- Les commits non-fusion (`git log --oneline --no-merges 2dde0c0..HEAD`) sont au nombre de 13 ; ceux d'un lot partent avec sa fusion.
- Aucune migration ajoutée : un retour arrière n'exige aucune opération sur la base.

## 6. Font Awesome : plan de retrait

Ne rien supprimer avant décision. Ce qui suit est un état des lieux et une proposition.

### 6.1 État des lieux (reproductible)

| Constat | Commande | Résultat du 2026-12-21 |
|---|---|---|
| Fichiers Font Awesome suivis par git | `git ls-files static/webfonts static/css_root/all.min.css static/css_root/fontawesome.css \| wc -l` | 17 (15 polices + 2 feuilles) |
| Poids | `find static/webfonts -type f -print0 \| xargs -0 cat \| wc -c` ; `wc -c static/css_root/{all.min,fontawesome}.css` | 2 750 293 + 59 119 + 57 874 = 2 867 286 o |
| Classes `fa*` dans les gabarits, scripts et Python | `grep -rnE 'class="[^"]*\bfa[srlb]?\b\|class="[^"]*\bfa-[a-z]' --include='*.html' --include='*.js' --include='*.py' .` (hors `docs/`, `XXL-LOCKIMMO_UI_Premium_V2/`) | 1 gabarit : `accounts/templates/accounts/reinitialisation-du-mot-de-passe.html:105`, `class="fa-qs …"` (ce n'est pas une classe Font Awesome) ; 1 test négatif : `tests/test_migration_comptes.py:126` (`assertNotIn('class="fa '`) |
| Règle CSS `.fa` hors Font Awesome | `grep -n "\.fa " accounts/static/css/globals.css` | `accounts/static/css/globals.css:28` ; ce fichier n'est cité que par le gabarit orphelin ci-dessus |
| Pages qui chargent la feuille | `grep -n stylesheet templates/base_*.html` | aucune (`base_app`, `base_acces`, `base_erreur`) |
| **Gabarit qui la charge encore** | `grep -rlE "fontawesome\|all\.min\.css\|css_root" --include='*.html' .` | **`accounts/templates/email-login/send-login.html:11-13`** (Bootstrap CSS, `all.min.css`, `fontawesome.css`) et `:15,33,34` (htmx, jQuery, Bootstrap JS). Rendu par `accounts.utility.function.send_email_login`, appelée à `accounts/views.py:67` |
| Références dans `tests/` | `grep -rnE "fontawesome\|all\.min\.css\|webfonts\|css_root" tests` | 5 fichiers `tests/test_migration_{comptes,extranet,cptable,travaux,finance}.py`, tous dans une liste `ACTIFS_HISTORIQUES` utilisée en `assertNotIn` : des gardes négatives, qui resteront vraies après suppression |
| Références dans `docs/` et ailleurs | même grep | `docs/ops/TABLEAU_DROITS_CODE.md:55,69,72,154,155` (inventaire de licences : polices SIL OFL, icônes CC BY 4.0, code MIT) ; `docs/UX_DESIGN_SYSTEM.md:286` ; `docs/design-system/01,02,09,11` |
| Références cachées dans les polices | `all.min.css` cite `../webfonts/…` | les 15 polices ne sont référencées que par ces deux feuilles (`test_no_image_or_font_is_left_without_a_reference` passe aujourd'hui grâce à elles) |

Conséquence : la phrase « plus aucun gabarit actif ne charge Font Awesome » est vraie pour les pages web, **fausse pour le courriel d'identifiants** (`send-login.html`). Utilité réelle de ces `<link>` dans un courriel (la plupart des clients de messagerie ignorent les feuilles externes ; l'URL serait en outre relative) : non vérifié.

### 6.2 Scénarios

| | Contenu | Effet sur le poids servi | Effet sur le dépôt | Risque |
|---|---|---|---|---|
| **A** | Supprimer `static/webfonts/`, `static/css_root/fontawesome.css`, `static/css_root/all.min.css` après garde-fou ; retirer d'abord les 2 `<link>` de `send-login.html` | −2,87 Mo dans `collectstatic` et l'image Docker | −2,87 Mo dans l'arbre ; l'historique ne rétrécit pas (§6.4) | Casse `test_every_literal_static_reference_in_templates_resolves` tant que `send-login.html` n'est pas corrigé ; mise à jour de `TABLEAU_DROITS_CODE.md` (licences) |
| **B** | Garder en archive hors de `static/` | −2,87 Mo servis, 0 dans le dépôt | aucun gain | Placé hors `docs/` et `tests/`, un `.css` d'archive est parcouru par `tests/test_feuilles_de_style.py` (`IGNORES` n'exclut que `docs`, `tests`, `.venv`, `media`…) et risque d'être signalé orphelin : probable, non essayé |
| **C** | Ne rien faire | 0 | 0 | Un gabarit futur peut recharger Font Awesome sans alerte ; poids mort servi par `collectstatic` ; l'inventaire de licences continue d'imposer l'attribution CC BY 4.0 (`all.min.css` n'a pas la mention : `TABLEAU_DROITS_CODE.md:155`) |

### 6.3 Recommandation : A, en quatre étapes

Motif : B ne retire rien d'utile (git conserve déjà les fichiers), C laisse un piège (réintroduction silencieuse, obligation d'attribution sur un fichier inutilisé), et A est réversible par `git revert` ou `git checkout <commit> -- static/webfonts …`. L'écart de mesure à connaître : rien n'a été chronométré, le gain servi est un gain de poids de déploiement, pas de temps de page (les pages ne téléchargent déjà pas ces fichiers).

Séquence sûre :
1. **Garde-fou d'abord** : ajouter un test (par exemple dans `tests/test_feuilles_de_style.py`) qui parcourt les gabarits `.html` et échoue si l'un contient une classe `fa`, `fas`, `far`, `fab` ou `fa-<nom>` dans un attribut `class`, ou une référence à `css_root/all.min.css`, `css_root/fontawesome.css` ou `webfonts/`. Il doit exclure explicitement le gabarit orphelin `reinitialisation-du-mot-de-passe.html` (déjà listé comme orphelin par `tests/test_acces_l3.py:112`, et dont `fa-qs` n'est pas Font Awesome) — ou ce gabarit est supprimé dans le même lot. Le test échoue aujourd'hui à cause de `send-login.html` : c'est voulu, il prouve que le garde-fou voit le dernier consommateur. Corriger `send-login.html` (retirer les trois `<link>` ; décider du sort de Bootstrap/htmx/jQuery de ce même gabarit, qui n'est pas dans le périmètre de la suppression Font Awesome) pour le rendre vert.
2. **Retirer les fichiers** : `git rm -r static/webfonts static/css_root/fontawesome.css static/css_root/all.min.css`. Mettre à jour `docs/ops/TABLEAU_DROITS_CODE.md` (lignes 55, 72, 154, 155) et `docs/UX_DESIGN_SYSTEM.md:286`. Décider séparément de `accounts/static/css/globals.css:28` (règle `.fa` morte).
3. **Vérifier** : `python manage.py test tests.test_feuilles_de_style` (références littérales et `url()` encore résolues, aucune police orpheline), la suite complète (3057 attendus, moins les tests éventuellement retirés), puis `DJANGO_DEBUG=true DJANGO_STATIC_ROOT=<tmp> python manage.py collectstatic --noinput` (doit réussir comme aujourd'hui ; compte attendu : 379 moins les 15 polices et 2 feuilles = 362, sous réserve des 5 conflits ignorés) et le rendu du courriel `send_email_login` en test (couvert par `tests/test_legacy_hardening.py:209` seulement en cas d'erreur d'envoi : le chemin nominal du gabarit n'a pas de test dédié repéré — à ajouter).
4. **Historique** : git conserve les 17 fichiers ; retour possible par `git checkout <commit-avant-retrait> -- static/webfonts static/css_root/fontawesome.css static/css_root/all.min.css`. Les fichiers ont été ajoutés au commit `f394eb6` (« commit 15 oct 2022 »).

### 6.4 Ce que la suppression ne règle pas
- **Taille de l'historique git** : les 17 blobs pèsent 2 867 286 o bruts et 1 283 362 o compressés dans le paquet (`git rev-list --all --objects -- <chemins> | git cat-file --batch-check='%(objecttype) %(objectsize) %(objectsize:disk) %(rest)'`), sur un paquet total de 5 487 Kio (`git count-objects -v`, `size-pack`). Un clone continue de les télécharger. Seule une réécriture d'historique (`git filter-repo`) les ôterait ; elle change tous les identifiants de commit, invaliderait `git revert -m 1 <fusion>` sur les anciens identifiants et les PR ouvertes : **non recommandée** ici, et non essayée.
- Le poids de Bootstrap (`bootstrap.min.css` 159 702 o, `bootstrap.min.js` 60 010 o), jQuery (88 145 o), htmx (39 433 o), tous consommés par le seul `send-login.html` : décision distincte, même méthode possible, et c'est eux qui causent la réserve `.map` de `09_PERFORMANCE.md` §5.
- L'obligation de licence : tant que les fichiers sont dans l'arbre, `TABLEAU_DROITS_CODE.md` doit les inventorier ; après suppression, la mention d'attribution CC BY 4.0 cesse d'être due pour ces fichiers (avis juridique : non vérifié).
