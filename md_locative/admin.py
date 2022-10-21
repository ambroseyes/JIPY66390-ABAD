from django.contrib import admin

from md_locative.models import FICHE_INFOS_PROPRIETAIRE_EXTRANET, FICHE_BIEN_LOCATIVE_locat, FICHE_CONTACT_locat, FICHE_LOCATAIRE_locat, FICHE_LOCATION_locat, FICHE_PROPRIETAIRE_locat




admin.site.register(FICHE_PROPRIETAIRE_locat)
admin.site.register(FICHE_LOCATAIRE_locat)
admin.site.register(FICHE_CONTACT_locat)
admin.site.register(FICHE_BIEN_LOCATIVE_locat)
admin.site.register(FICHE_INFOS_PROPRIETAIRE_EXTRANET)
admin.site.register(FICHE_LOCATION_locat)
