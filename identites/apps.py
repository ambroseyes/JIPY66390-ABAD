from django.apps import AppConfig


class IdentitesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "identites"
    verbose_name = "Identités fédérées"

    def ready(self):
        from identites import signaux  # noqa: F401  (branche l'horodatage de la dernière authentification)
        from identites import checks  # noqa: F401  (enregistre le contrôle de déploiement de la limitation de débit, SEC-07)
