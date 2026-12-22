from django.apps import AppConfig


class MdLocativeConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'md_locative'

    def ready(self):
        from md_locative import relance_assistee

        relance_assistee.enregistrer_si_absente()  # action « relancer un loyer impayé » : plafond « assisté », aucun exécuteur (INV-15)

        from md_locative import entree, portail

        entree.brancher(entree.ACCES_EXTERNE, portail.brancher_entree)  # étape « accès externe » de l'entrée d'un locataire (INV-07 <- INV-16)
