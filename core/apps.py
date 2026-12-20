from django.apps import AppConfig


class CoreConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "core"

    def ready(self):
        from django.db.models.signals import post_migrate

        # Après chaque migrate (et chaque vidage de base des tests) : permissions et rôles système présents.
        from core import (
            maintenance_taches,
            signals,  # noqa: F401 - branche la création automatique d'organisation
        )
        from core.catalogue import assurer_catalogue

        maintenance_taches.enregistrer()  # action « traiter une alerte de maintenance » (MAINT-2b)
        post_migrate.connect(assurer_catalogue, sender=self, dispatch_uid="core.assurer_catalogue")
