from django.contrib import admin

from md_cptable.models import FICHE_CLASSE_COMPTABLE, FICHE_COMPTE_COMPTABLE, FICHE_JOURNAL_COMPTABLE, FICHE_PAIEMENT_CARTE_BANCAIRE, FICHE_TYPE_COMPTABILITE, OPERATION_DIVERSE



admin.site.register(FICHE_COMPTE_COMPTABLE)
admin.site.register(FICHE_CLASSE_COMPTABLE)
admin.site.register(FICHE_TYPE_COMPTABILITE)
admin.site.register(FICHE_JOURNAL_COMPTABLE)


@admin.register(FICHE_PAIEMENT_CARTE_BANCAIRE)
class PaiementCarteBancaireAdmin(admin.ModelAdmin):
    """La clé privée n'est affichée ni modifiable depuis l'administration."""

    exclude = ("cle_privee",)
    list_display = ("cle_public", "user")

admin.site.register(OPERATION_DIVERSE)
