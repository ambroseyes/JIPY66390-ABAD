from django.apps import AppConfig


class IsolationRlsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "isolation_rls"
    verbose_name = "Isolation par agence en base (PostgreSQL Row-Level Security)"

    def ready(self):
        from isolation_rls import controles  # noqa: F401 - enregistre les contrôles système
