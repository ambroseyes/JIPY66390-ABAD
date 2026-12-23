# Chiffres mesurés sur le code

> **Fichier GÉNÉRÉ** par `scripts/generer_chiffres.py --ecrire` : ne pas modifier à la main. `tests/test_chiffres_documentation.py` le compare à la mesure vivante et échoue au moindre écart.

Date : 2026-12-23 · commit mesuré : `860a609`.

| Clé | Valeur | Périmètre de comptage |
|---|---|---|
| `applications_locales` | 19 | Nombre d'applications locales (voir `applications_locales`). |
| `modeles_concrets` | 102 | Modèles concrets (`AppConfig.get_models()`) des applications locales, hors tables `through` auto-créées. |
| `modeles_abstraits` | 5 | Classes `models.Model` abstraites (`Meta.abstract = True`) DÉFINIES dans un `models*.py` (ou paquet `models/`) d'une application locale. Une classe abstraite importée d'une autre application n'est comptée que chez son auteur. |
| `cles_etrangeres` | 203 | Champs `ForeignKey` (hors `OneToOneField`, sous-classe de `ForeignKey`) vus sur les modèles CONCRETS des applications locales, c.-à-d. une colonne par table : un champ hérité d'une classe abstraite compte une fois par modèle concret qui en hérite (donc ≠ nombre d'appels littéraux `ForeignKey(` du source). |
| `cles_un_a_un` | 17 | Champs `OneToOneField` sur les modèles concrets des applications locales (liens de parent d'héritage multi-table inclus). |
| `many_to_many` | 6 | Champs `ManyToManyField` déclarés (`local_many_to_many`) sur les modèles concrets des applications locales. |
| `contraintes_unique` | 61 | `UniqueConstraint` de `Meta.constraints` des modèles CONCRETS des applications locales (hérités d'un abstrait inclus par modèle concret). `unique=True` et `unique_together` ne sont PAS comptés. |
| `contraintes_check` | 41 | `CheckConstraint` de `Meta.constraints` des modèles CONCRETS des applications locales (même règle d'héritage : une contrainte d'un abstrait compte une fois par modèle concret). |
| `migrations` | 120 | Migrations sur disque des applications locales, lues par `MigrationLoader` (sans base : `connection=None`). |
| `routes_hors_admin` | 231 | Routes feuilles (`URLPattern`) du résolveur racine (`ROOT_URLCONF`), obtenues en parcourant les `include()` récursivement. Exclues : tout le sous-arbre `admin/` (préfixe de premier niveau) et la route de service des fichiers médias (`django.views.static`, présente seulement si DEBUG). Une route avec plusieurs verbes compte une fois. |
| `gabarits_html_suivis` | 192 | Fichiers `*.html` suivis par Git (`git ls-files`) dans les dossiers des applications locales et dans `templates/`. Hors kit `XXL-LOCKIMMO_UI_Premium_V2/`, hors `static/`, hors fichiers non suivis. |
| `fichiers_de_test_suivis` | 252 | Fichiers dont le nom de base correspond à `test_*.py`, suivis par Git, à tout niveau (dossier `tests/` et applications). Hors kit `XXL-LOCKIMMO_UI_Premium_V2/`. Les modules d'appui (`support_*.py`, `factories.py`) ne sont pas comptés. |
