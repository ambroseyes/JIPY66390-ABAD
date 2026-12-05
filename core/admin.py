from django.contrib import admin, messages

from core.models import DocumentJuridique, DocumentJuridiqueError


@admin.register(DocumentJuridique)
class DocumentJuridiqueAdmin(admin.ModelAdmin):
    """Relecture et publication des documents juridiques. Une version publiée est en lecture seule et ne se supprime pas ; la publication est
    un acte explicite (action « Publier »), refusé tant que le texte porte une marque de brouillon."""
    list_display = ("type", "version", "langue", "titre", "statut", "publie_le", "en_vigueur_le")
    list_filter = ("type", "langue", "statut")
    ordering = ("type", "langue", "-version")
    actions = ["publier_les_documents"]

    def get_readonly_fields(self, request, obj=None):
        base = ("empreinte", "statut", "publie_le", "en_vigueur_le", "cree_le")
        if obj is not None and obj.est_publie:
            return base + ("type", "version", "langue", "titre", "contenu")
        return base

    def has_delete_permission(self, request, obj=None):
        if obj is not None and obj.est_publie:
            return False
        return super().has_delete_permission(request, obj)

    @admin.action(description="Publier les documents sélectionnés (version figée)")
    def publier_les_documents(self, request, queryset):
        for document in queryset:
            try:
                document.publier()
            except DocumentJuridiqueError as erreur:
                self.message_user(request, f"{document} : {erreur}", level=messages.ERROR)
            else:
                self.message_user(request, f"{document} : publié, en vigueur le {document.en_vigueur_le:%d/%m/%Y}.", level=messages.SUCCESS)

    def get_actions(self, request):
        actions = super().get_actions(request)
        actions.pop("delete_selected", None)       # la suppression en masse passerait outre la règle des versions publiées
        return actions
