from django.contrib import admin

from md_travaux.models import (
    FICHE_AUTRE_INFOS, 
    FICHE_CARNET_BORD, 
    FICHE_DEMANDE_AVIS, 
    FICHE_DOSSIER_TRAVAUX, 
    FICHE_EQUIPEMENT_COPROPRIETE, 
    FICHE_EQUIPEMENT_GESTION_LOCATIVE, 
    FICHE_INTERVENTION, 
    FICHE_NUMEROTATION_ORDRE_SERVICE, 
    FICHE_ORDRE_SERVICE, 
    FICHE_PHOTO, 
    FICHE_PHOTO_SINISTRE, 
    FICHE_PROPOSITION, 
    FICHE_SINISTRE, 
    FICHE_TYPE_EQUIPEMENT, 
    FICHE_TYPE_INCIDENT, 
    FICHE_TYPE_TRAVAUX
)


admin.site.register(FICHE_EQUIPEMENT_GESTION_LOCATIVE)
admin.site.register(FICHE_EQUIPEMENT_COPROPRIETE)
admin.site.register(FICHE_TYPE_EQUIPEMENT)
admin.site.register(FICHE_NUMEROTATION_ORDRE_SERVICE)
admin.site.register(FICHE_PHOTO_SINISTRE)
admin.site.register(FICHE_CARNET_BORD)
admin.site.register(FICHE_TYPE_INCIDENT)
admin.site.register(FICHE_SINISTRE)
admin.site.register(FICHE_INTERVENTION)
admin.site.register(FICHE_ORDRE_SERVICE)
admin.site.register(FICHE_DOSSIER_TRAVAUX)
admin.site.register(FICHE_PHOTO)
admin.site.register(FICHE_TYPE_TRAVAUX)
admin.site.register(FICHE_AUTRE_INFOS)
admin.site.register(FICHE_PROPOSITION)
admin.site.register(FICHE_DEMANDE_AVIS)
