from django.apps import AppConfig


class MdEtatLieuConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'md_etat_lieu'

    def ready(self):
        from md_etat_lieu import service
        from md_locative import entree

        entree.brancher(entree.ETAT_DES_LIEUX, service.brancher_entree)  # étape « état des lieux » de l'entrée d'un locataire (INV-07 <- INV-11)
