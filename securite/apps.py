from django.apps import AppConfig


class SecuriteConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "securite"
    verbose_name = "Sécurité (second facteur, administration, journal)"

    def ready(self):
        from django.contrib import admin

        from securite import checks, signaux  # noqa: F401 - enregistrent les contrôles et les récepteurs de signaux
        from securite.administration import securiser_site

        securiser_site(admin.site)
