from django.apps import AppConfig


class MdGedConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'md_GED'

    def ready(self):
        from abonnements.compteurs import enregistrer_compteur

        def documents(organisation):
            from md_GED.models import FICHE_DOCUMENT
            return FICHE_DOCUMENT.objects.filter(organisation=organisation).count()

        enregistrer_compteur("documents", documents)     # la facturation ne connaît pas la GED : c'est elle qui déclare son compteur

        def stockage_mo(organisation):
            """Octets des fichiers de l'agence (documents, dépôts de baux, photos d'états des lieux), arrondis au Mo supérieur ; un fichier introuvable compte pour 0."""
            from django.db.models import Sum
            from md_etat_lieu.models import PhotoEtatDesLieux
            from md_GED.models import FICHE_DOCUMENT
            from md_locative.models import DepotBail
            total = 0
            total += DepotBail.objects.filter(organisation=organisation).aggregate(s=Sum("taille"))["s"] or 0
            total += PhotoEtatDesLieux.objects.filter(piece__edl__organisation=organisation).aggregate(s=Sum("taille"))["s"] or 0
            for fiche in FICHE_DOCUMENT.objects.filter(organisation=organisation).exclude(fichier=""):
                try:
                    total += fiche.fichier.size
                except OSError:
                    continue
            return -(-total // (1024 * 1024))

        enregistrer_compteur("stockage_mo", stockage_mo)
