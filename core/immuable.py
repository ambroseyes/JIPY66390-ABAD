"""Modèles à écriture seule : une ligne créée ne se modifie ni ne se supprime (journaux, écritures comptables).

Chaque modèle choisit l'erreur qu'il lève (`erreur_immuabilite`) pour que son domaine reste lisible. `update` et `delete` en masse sont refusés
aussi : sinon un `queryset.update(...)` contournerait la règle sans passer par `save()`. Les suppressions en cascade d'un compte restent
bloquées par les clés étrangères protégées.
"""
from django.db import models


class ImmuabiliteError(ValueError):
    """Une modification ou une suppression d'une ligne immuable a été demandée."""


class ImmuableQuerySet(models.QuerySet):
    def update(self, **_champs):
        raise self.model.erreur_immuabilite(f"{self.model._meta.verbose_name} : immuable, on corrige par un mouvement inverse.")

    def delete(self):
        raise self.model.erreur_immuabilite(f"{self.model._meta.verbose_name} : immuable, on corrige par un mouvement inverse.")


class ModeleImmuable(models.Model):
    erreur_immuabilite = ImmuabiliteError
    objects = ImmuableQuerySet.as_manager()

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise self.erreur_immuabilite(f"{self._meta.verbose_name} : une ligne enregistrée ne se modifie pas.")
        super().save(*args, **kwargs)

    def delete(self, *_args, **_kwargs):
        raise self.erreur_immuabilite(f"{self._meta.verbose_name} : une ligne enregistrée ne se supprime pas.")
