"""Mesure, depuis le code vivant, les chiffres cités par la documentation (P0-09, DB-14).

Chaque fonction est pure (aucune écriture, aucun réseau, aucune base de données) et renvoie un entier.
Le périmètre de comptage est écrit dans la docstring ET repris par `PERIMETRES` (utilisé par le générateur
`scripts/generer_chiffres.py`). Aucun chiffre n'est codé en dur ici : tout vient de `django.apps`,
de l'introspection des modèles, du chargeur de migrations, du résolveur d'URL et de `git ls-files`.

Les fonctions qui parcourent les modèles, les migrations ou les URL supposent `django.setup()` déjà fait.
Les fonctions qui lisent Git lèvent `GitIndisponible` si `git` ou le dépôt manque (ex. image Docker sans `.git`).
"""
from __future__ import annotations

import fnmatch
import importlib
import inspect
import subprocess
from pathlib import Path
from typing import Callable, Iterable

from django.apps import AppConfig, apps
from django.conf import settings
from django.db import models
from django.db.migrations.loader import MigrationLoader
from django.urls import URLPattern, URLResolver, get_resolver

RACINE = Path(settings.BASE_DIR)
DOSSIER_KIT_UI = "XXL-LOCKIMMO_UI_Premium_V2"
PREFIXE_ADMIN = "admin/"
MOTIF_FICHIER_TEST = "test_*.py"


class GitIndisponible(RuntimeError):
    """`git ls-files` n'a pas pu être exécuté (pas de git, ou pas de dépôt)."""


def applications_locales() -> list[AppConfig]:
    """Applications de `INSTALLED_APPS` dont le dossier est un dossier de premier niveau du dépôt.

    Exclut Django et les bibliothèques tierces (installées dans le venv, hors du dépôt)."""
    return [cfg for cfg in apps.get_app_configs() if Path(cfg.path).resolve().parent == RACINE.resolve()]


def _modeles_concrets() -> list[type[models.Model]]:
    """Modèles concrets des applications locales (tables `through` auto-créées exclues, proxys inclus par Django)."""
    return [modele for cfg in applications_locales() for modele in cfg.get_models()]


def nombre_applications_locales() -> int:
    """Nombre d'applications locales (voir `applications_locales`)."""
    return len(applications_locales())


def nombre_modeles_concrets() -> int:
    """Modèles concrets (`AppConfig.get_models()`) des applications locales, hors tables `through` auto-créées."""
    return len(_modeles_concrets())


def _modules_de_modeles(cfg: AppConfig) -> Iterable[object]:
    """Modules `models` / `models*.py` à la racine de l'application, ou sous-modules du paquet `models/`."""
    racine_app = Path(cfg.path)
    noms = {chemin.stem for chemin in racine_app.glob("models*.py")}
    noms |= {f"models.{chemin.stem}" for chemin in (racine_app / "models").glob("*.py")} if (racine_app / "models").is_dir() else set()
    for nom in sorted(noms):
        yield importlib.import_module(f"{cfg.name}.{nom}")


def _classes_definies_dans_les_modeles() -> set[type[models.Model]]:
    """Classes `models.Model` (abstraites ou concrètes) définies dans un `models*.py` d'une application locale."""
    trouvees: set[type] = set()
    for cfg in applications_locales():
        for module in _modules_de_modeles(cfg):
            for _, classe in inspect.getmembers(module, inspect.isclass):
                if issubclass(classe, models.Model) and classe.__module__ == module.__name__:
                    trouvees.add(classe)
    return trouvees


def nombre_modeles_abstraits() -> int:
    """Classes `models.Model` abstraites (`Meta.abstract = True`) DÉFINIES dans un `models*.py` (ou paquet `models/`)
    d'une application locale. Une classe abstraite importée d'une autre application n'est comptée que chez son auteur."""
    return sum(1 for classe in _classes_definies_dans_les_modeles() if classe._meta.abstract)


def _champs_relationnels(classes: Iterable[type[models.Model]], types: tuple[type, ...], exclus: tuple[type, ...] = ()) -> int:
    total = 0
    for classe in classes:
        champs = [*classe._meta.local_fields, *classe._meta.local_many_to_many]
        total += sum(1 for champ in champs if isinstance(champ, types) and not isinstance(champ, exclus))
    return total


def _contraintes(classes: Iterable[type[models.Model]], classe_contrainte: type) -> int:
    return sum(1 for classe in classes for contrainte in classe._meta.constraints if isinstance(contrainte, classe_contrainte))


def nombre_cles_etrangeres() -> int:
    """Champs `ForeignKey` (hors `OneToOneField`, sous-classe de `ForeignKey`) vus sur les modèles CONCRETS des
    applications locales, c.-à-d. une colonne par table : un champ hérité d'une classe abstraite compte une fois par
    modèle concret qui en hérite (donc ≠ nombre d'appels littéraux `ForeignKey(` du source)."""
    return _champs_relationnels(_modeles_concrets(), (models.ForeignKey,), (models.OneToOneField,))


def nombre_cles_un_a_un() -> int:
    """Champs `OneToOneField` sur les modèles concrets des applications locales (liens de parent d'héritage multi-table inclus)."""
    return _champs_relationnels(_modeles_concrets(), (models.OneToOneField,))


def nombre_many_to_many() -> int:
    """Champs `ManyToManyField` déclarés (`local_many_to_many`) sur les modèles concrets des applications locales."""
    return _champs_relationnels(_modeles_concrets(), (models.ManyToManyField,))


def nombre_contraintes_unique() -> int:
    """`UniqueConstraint` de `Meta.constraints` des modèles CONCRETS des applications locales (hérités d'un abstrait
    inclus par modèle concret). `unique=True` et `unique_together` ne sont PAS comptés."""
    return _contraintes(_modeles_concrets(), models.UniqueConstraint)


def nombre_contraintes_check() -> int:
    """`CheckConstraint` de `Meta.constraints` des modèles CONCRETS des applications locales (même règle d'héritage :
    une contrainte d'un abstrait compte une fois par modèle concret)."""
    return _contraintes(_modeles_concrets(), models.CheckConstraint)


def nombre_migrations() -> int:
    """Migrations sur disque des applications locales, lues par `MigrationLoader` (sans base : `connection=None`)."""
    etiquettes = {cfg.label for cfg in applications_locales()}
    chargeur = MigrationLoader(None, ignore_no_migrations=True)
    return sum(1 for (etiquette, _nom) in chargeur.disk_migrations if etiquette in etiquettes)


def _est_service_media(motif: URLPattern) -> bool:
    """Vrai pour la route de fichiers médias ajoutée par `static()` en DEBUG (dépend de l'environnement, exclue)."""
    rappel = getattr(motif.callback, "__module__", "")
    return rappel in ("django.views.static", "core.media_publics")   # SEC-12 : la route restreinte des logos remplace `static()`


def _feuilles(resolveur: URLResolver, prefixe_ignore: str | None = None, niveau_racine: bool = True) -> Iterable[URLPattern]:
    for motif in resolveur.url_patterns:
        if isinstance(motif, URLResolver):
            if niveau_racine and prefixe_ignore and str(motif.pattern) == prefixe_ignore:
                continue
            yield from _feuilles(motif, prefixe_ignore, niveau_racine=False)
        elif not _est_service_media(motif):
            yield motif


def nombre_routes_hors_admin() -> int:
    """Routes feuilles (`URLPattern`) du résolveur racine (`ROOT_URLCONF`), obtenues en parcourant les `include()`
    récursivement. Exclues : tout le sous-arbre `admin/` (préfixe de premier niveau) et la route de service des
    fichiers médias (`django.views.static`, présente seulement si DEBUG). Une route avec plusieurs verbes compte une fois."""
    return sum(1 for _ in _feuilles(get_resolver(), prefixe_ignore=PREFIXE_ADMIN))


def _fichiers_suivis() -> list[str]:
    try:
        sortie = subprocess.run(["git", "ls-files"], cwd=RACINE, capture_output=True, text=True, check=True)  # noqa: S603,S607 - commande fixe
    except (OSError, subprocess.CalledProcessError) as erreur:
        raise GitIndisponible(str(erreur)) from erreur
    return [ligne for ligne in sortie.stdout.splitlines() if ligne and not ligne.startswith(f"{DOSSIER_KIT_UI}/")]


def nombre_gabarits_html_suivis() -> int:
    """Fichiers `*.html` suivis par Git (`git ls-files`) dans les dossiers des applications locales et dans `templates/`.
    Hors kit `XXL-LOCKIMMO_UI_Premium_V2/`, hors `static/`, hors fichiers non suivis."""
    dossiers = tuple(f"{Path(cfg.path).name}/" for cfg in applications_locales()) + ("templates/",)
    return sum(1 for chemin in _fichiers_suivis() if chemin.endswith(".html") and chemin.startswith(dossiers))


def nombre_fichiers_de_test_suivis() -> int:
    """Fichiers dont le nom de base correspond à `test_*.py`, suivis par Git, à tout niveau (dossier `tests/` et applications).
    Hors kit `XXL-LOCKIMMO_UI_Premium_V2/`. Les modules d'appui (`support_*.py`, `factories.py`) ne sont pas comptés."""
    return sum(1 for chemin in _fichiers_suivis() if fnmatch.fnmatch(Path(chemin).name, MOTIF_FICHIER_TEST))


def commit_court() -> str:
    """Hachage abrégé de `HEAD` (`git rev-parse --short`), ou `inconnu` hors dépôt."""
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=RACINE, capture_output=True, text=True, check=True).stdout.strip()  # noqa: S603,S607
    except (OSError, subprocess.CalledProcessError):
        return "inconnu"


# Clé stable (utilisée dans le fichier généré) -> (mesure, périmètre en une ligne). Source unique pour le générateur et le test.
MESURES: dict[str, Callable[[], int]] = {
    "applications_locales": nombre_applications_locales,
    "modeles_concrets": nombre_modeles_concrets,
    "modeles_abstraits": nombre_modeles_abstraits,
    "cles_etrangeres": nombre_cles_etrangeres,
    "cles_un_a_un": nombre_cles_un_a_un,
    "many_to_many": nombre_many_to_many,
    "contraintes_unique": nombre_contraintes_unique,
    "contraintes_check": nombre_contraintes_check,
    "migrations": nombre_migrations,
    "routes_hors_admin": nombre_routes_hors_admin,
    "gabarits_html_suivis": nombre_gabarits_html_suivis,
    "fichiers_de_test_suivis": nombre_fichiers_de_test_suivis,
}


def perimetre(cle: str) -> str:
    """Première phrase de la docstring de la fonction de mesure : le périmètre, sur une ligne."""
    return " ".join((MESURES[cle].__doc__ or "").split())


def mesurer_tout() -> dict[str, int]:
    """Exécute toutes les mesures dans l'ordre de `MESURES`."""
    return {cle: mesure() for cle, mesure in MESURES.items()}
