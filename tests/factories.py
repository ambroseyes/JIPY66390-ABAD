"""Fabriques d'objets de test partagées."""
import datetime
import decimal
import itertools

from django.apps import apps
from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.core.paginator import Page
from django.db import models
from django.db.models.query import QuerySet

from core.models import RattacheAUneAgence

_unique = itertools.count(1)

# Modèles dont une contrainte de la base exige une valeur que la fabrique ne peut pas deviner (champs facultatifs mais « l'un des deux »).
# Une valeur appelable est évaluée à chaque fabrication (contrainte d'unicité : deux périodes ne peuvent pas commencer le même jour).
VALEURS_PAR_DEFAUT = {
    "md_finance.FICHE_PRET_IMMOBILIER": {"duree_pret": 240},   # mois : la base borne la durée de 1 à 600
    "md_cptable.OPERATION_DIVERSE": {"debit": decimal.Decimal("10.00")},
    "md_cptable.LigneEcriture": {"debit": decimal.Decimal("10.00")},
    "md_cptable.PeriodeComptable": {"debut": lambda: datetime.date(2000, 1, 1) + datetime.timedelta(days=next(_unique)),
                                    "fin": datetime.date(2099, 12, 31)},
}

# Valeurs qui dépendent du propriétaire de la fabrique (une contrainte de la base exige une fiche liée que la fabrique ne crée pas pour une clé facultative).
# Chaque entrée reçoit (propriétaire, profondeur) et renvoie la valeur du champ.
VALEURS_LIEES_AU_PROPRIETAIRE = {
    "md_locative.AccesExterne": {
        "role": lambda owner, depth: "locataire",
        "locataire": lambda owner, depth: make(apps.get_model("md_locative", "FICHE_LOCATAIRE_locat"), owner, depth + 1),
    },
}


def make(model, owner, _depth=0, **overrides):
    """Crée une instance minimale valide ; les parents obligatoires appartiennent aussi à `owner`.

    `overrides` impose la valeur d'un champ (par son nom, ou par son `attname` pour une clé brute : `type_incident_id=0`),
    ce qui permet de casser une dépendance circulaire entre modèles.
    """
    par_defaut = {cle: (valeur() if callable(valeur) else valeur) for cle, valeur in VALEURS_PAR_DEFAUT.get(model._meta.label, {}).items()}
    liees = {cle: valeur(owner, _depth) for cle, valeur in VALEURS_LIEES_AU_PROPRIETAIRE.get(model._meta.label, {}).items()}
    overrides = {**par_defaut, **liees, **overrides}
    values = {}
    for field in model._meta.concrete_fields:
        if field.primary_key:
            continue
        if field.name in overrides or field.attname in overrides:
            key = field.name if field.name in overrides else field.attname
            values[key] = overrides[key]
            continue
        if field.is_relation and field.related_model is User:
            values[field.name] = owner
            continue
        if field.name == "organisation" and issubclass(model, RattacheAUneAgence) and not any(f.name == "user" for f in model._meta.concrete_fields):
            # Référentiel d'agence sans auteur (bien, type de bail, type de travaux, lieu) : l'agence du propriétaire de la fabrique.
            adhesion = owner.adhesions.order_by("pk").first()
            values[field.name] = adhesion.organisation if adhesion else None
            continue
        required = not (field.null or field.blank or field.has_default())
        if not required:
            continue
        kind = field.get_internal_type()
        if field.is_relation:
            values[field.name] = make(field.related_model, owner, _depth + 1)
        elif field.choices:
            values[field.name] = field.choices[0][0]
        elif kind in ("CharField", "TextField", "SlugField", "EmailField"):
            n = next(_unique)
            texte = f"u{n}@x.fr" if kind == "EmailField" else f"marqueur{n}"
            if field.max_length and len(texte) > field.max_length:
                texte = f"m{n}"[:field.max_length]   # colonne courte (format, extension) : SQLite ignore la taille, PostgreSQL refuse le dépassement
            values[field.name] = texte
        elif kind in ("FileField", "ImageField"):
            values[field.name] = ContentFile(b"x", name="x.txt")
        elif kind == "DateField":
            values[field.name] = datetime.date.today()
        elif kind == "DateTimeField":
            values[field.name] = datetime.datetime.now(datetime.timezone.utc)
        elif kind == "DecimalField":
            values[field.name] = decimal.Decimal("1")
        elif kind == "BooleanField":
            values[field.name] = False
        else:
            values[field.name] = next(_unique)
    return model.objects.create(**values)


def objects_in(context):
    """Toutes les instances de modèles présentes dans le contexte d'une réponse."""
    found = []

    def walk(value):
        if isinstance(value, models.Model):
            found.append(value)
        elif isinstance(value, (QuerySet, Page, list, tuple, set)):
            for item in value:
                walk(item)
        elif isinstance(value, dict):
            for item in value.values():
                walk(item)

    for scope in context:
        for value in scope.flatten().values() if hasattr(scope, "flatten") else []:
            walk(value)
    return found


# Colonnes de TEXTE dans l'ancien schéma devenues des nombres (D2) : un texte de remplissage y serait refusé par la migration, à raison.
CHAMPS_ANCIENNEMENT_TEXTE_DEVENUS_NOMBRES = {"duree_pret", "taux_interet", "taux_ht", "taux_tva", "honoraire_ht_rech_locat", "honoraire_ht_etat_lieu"}


def make_old(apps, model, owner, _depth=0, **overrides):
    """Instance minimale d'un modèle *historique* (mêmes règles que tests.factories.make, sans méthodes du code courant)."""
    values = {}
    for field in model._meta.concrete_fields:
        if field.primary_key or field.null or field.has_default() or field.blank or field.name in overrides or field.attname in overrides:
            continue
        if field.is_relation:
            related = field.related_model
            values[field.name] = owner if related._meta.label == "auth.User" else make_old(apps, related, owner, _depth + 1)
        elif field.get_internal_type() == "DecimalField":
            values[field.name] = decimal.Decimal("1")
        elif field.get_internal_type() in ("IntegerField", "PositiveIntegerField", "BigIntegerField"):
            values[field.name] = _depth + 1
        elif field.get_internal_type() == "DateField":
            values[field.name] = datetime.date(2026, 1, 1)
        elif field.get_internal_type() == "BooleanField":
            values[field.name] = False
        else:
            # Tronqué à la taille de la colonne : SQLite l'ignore, PostgreSQL refuse une valeur trop longue.
            valeur_texte = "1" if field.name in CHAMPS_ANCIENNEMENT_TEXTE_DEVENUS_NOMBRES else f"v{_depth}-{field.name}"
            values[field.name] = valeur_texte[:field.max_length]
    return model.objects.create(**{**values, **overrides})
