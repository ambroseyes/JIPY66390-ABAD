from django.apps import AppConfig


class AbonnementsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "abonnements"
    verbose_name = "Abonnements et quotas"

    def ready(self):
        from abonnements import compteurs
        from abonnements.services import garde_invitation
        from core.politiques import enregistrer_garde_invitation

        compteurs.enregistrer_compteurs_de_la_plateforme()
        enregistrer_garde_invitation(garde_invitation)
