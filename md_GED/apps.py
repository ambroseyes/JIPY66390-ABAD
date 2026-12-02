from django.apps import AppConfig


class MdGedConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'md_GED'

    def ready(self):
        from abonnements.compteurs import enregistrer_compteur

        def documents(organisation):
            from md_GED.models import FICHE_DOCUMENT
            return FICHE_DOCUMENT.objects.filter(user__membre__organisation=organisation).count()

        enregistrer_compteur("documents", documents)     # la facturation ne connaît pas la GED : c'est elle qui déclare son compteur
