from django.contrib import admin

from md_finance.models import FICHE_ECHEANCE, FICHE_PRET_IMMOBILIER



admin.site.register(FICHE_PRET_IMMOBILIER)
admin.site.register(FICHE_ECHEANCE)
