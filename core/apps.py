from django.apps import AppConfig


class CoreConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "core"

    def ready(self):
        from django.contrib.auth import get_user_model
        from django.db.models.signals import post_migrate

        # Après chaque migrate (et chaque vidage de base des tests) : permissions et rôles système présents.
        from core import (
            maintenance_taches,
            signals,  # noqa: F401 - branche la création automatique d'organisation
        )
        from core.agence_active import adhesion_courante
        from core.catalogue import assurer_catalogue

        # `user.membre` : l'adhésion de l'agence ACTIVE (IAM-3). Un compte sans agence active lève une AttributeError (`getattr(user, "membre", None)` rend None).
        get_user_model().add_to_class("membre", property(adhesion_courante))
        maintenance_taches.enregistrer()  # action « traiter une alerte de maintenance » (MAINT-2b)
        post_migrate.connect(assurer_catalogue, sender=self, dispatch_uid="core.assurer_catalogue")
