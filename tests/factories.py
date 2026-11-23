"""Fabriques d'objets de test partagées."""
import datetime
import decimal
import itertools

from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.db import models
from django.db.models.query import QuerySet

_unique = itertools.count(1)


def make(model, owner, _depth=0):
    """Crée une instance minimale valide ; les parents obligatoires appartiennent aussi à `owner`."""
    values = {}
    for field in model._meta.concrete_fields:
        if field.primary_key:
            continue
        if field.is_relation and field.related_model is User:
            values[field.name] = owner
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
            values[field.name] = f"u{n}@x.fr" if kind == "EmailField" else f"marqueur{n}"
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
        elif isinstance(value, QuerySet) or isinstance(value, (list, tuple, set)):
            for item in value:
                walk(item)
        elif isinstance(value, dict):
            for item in value.values():
                walk(item)

    for scope in context:
        for value in scope.flatten().values() if hasattr(scope, "flatten") else []:
            walk(value)
    return found
