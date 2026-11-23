"""Stockage privé des documents : hors de MEDIA_ROOT, sans URL publique, noms non devinables."""
import os
import uuid
from pathlib import Path

from django.conf import settings
from django.core.files.storage import FileSystemStorage


class StockagePrive(FileSystemStorage):
    """Fichiers rangés sous PRIVATE_MEDIA_ROOT ; `.url` lève ValueError : aucun lien public n'existe."""

    @property
    def base_location(self):
        return settings.PRIVATE_MEDIA_ROOT

    @property
    def location(self):
        return os.path.abspath(self.base_location)

    @property
    def base_url(self):
        return None


def stockage_prive():
    return StockagePrive()


def chemin_document(instance, filename):
    """moduleGED/<compte>/<uuid>.<extension> : le nom d'origine n'apparaît jamais dans le chemin."""
    extension = Path(filename).suffix.lower()
    return f"moduleGED/{instance.user_id or 0}/{uuid.uuid4().hex}{extension}"
