from django.apps import AppConfig


class IdentitesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "identites"
    verbose_name = "Identités fédérées"

    def ready(self):
        from identites import signaux  # noqa: F401  (branche l'horodatage de la dernière authentification)
