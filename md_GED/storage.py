"""Stockage privé des documents : hors de MEDIA_ROOT, sans URL publique, noms non devinables."""
import os
import uuid
from pathlib import Path

from django.conf import settings
from django.core.files.storage import FileSystemStorage, storages
from storages.backends.s3 import S3Storage

AUCUN_LIEN = "Document privé : aucun lien public n'existe, il ne sort que par la vue de téléchargement contrôlée."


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


class StockagePriveS3(S3Storage):
    """Documents sous le préfixe privé d'un compartiment privé ; `.url` lève ValueError, comme sur le disque."""

    def url(self, name, parameters=None, expire=None, http_method=None):
        raise ValueError(AUCUN_LIEN)


def stockage_prive():
    """Stockage des documents GED : celui de STORAGES['prive'] en mode S3, sinon le dossier privé local."""
    if getattr(settings, "FICHIERS_STOCKAGE", "filesystem") == "s3":
        return storages["prive"]
    return StockagePrive()


def chemin_document(instance, filename):
    """moduleGED/<compte>/<uuid>.<extension> : le nom d'origine n'apparaît jamais dans le chemin."""
    extension = Path(filename).suffix.lower()
    return f"moduleGED/{instance.user_id or 0}/{uuid.uuid4().hex}{extension}"
