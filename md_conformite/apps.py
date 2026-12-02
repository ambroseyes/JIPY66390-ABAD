from django.apps import AppConfig


class MdConformiteConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'md_conformite'

    def ready(self):
        from md_conformite import autonomie

        autonomie.enregistrer()  # action et déclencheur du scénario « échéance contractuelle »
