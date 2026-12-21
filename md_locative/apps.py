from django.apps import AppConfig


class MdLocativeConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'md_locative'

    def ready(self):
        from md_locative import relance_assistee

        relance_assistee.enregistrer_si_absente()  # action « relancer un loyer impayé » : plafond « assisté », aucun exécuteur (INV-15)
