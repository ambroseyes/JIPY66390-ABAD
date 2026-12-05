from django.contrib import admin, messages

from core.models import AcceptationJuridique, DocumentJuridique, DocumentJuridiqueError


@admin.register(DocumentJuridique)
class DocumentJuridiqueAdmin(admin.ModelAdmin):
    """Relecture et publication des documents juridiques. Une version publiée est en lecture seule et ne se supprime pas ; la publication est
    un acte explicite (action « Publier »), refusé tant que le texte porte une marque de brouillon."""
    list_display = ("type", "version", "langue", "titre", "statut", "publie_le", "en_vigueur_le")
    list_filter = ("type", "langue", "statut")
    ordering = ("type", "langue", "-version")
    actions = ["publier_les_documents", "archiver_les_documents"]

    def get_readonly_fields(self, request, obj=None):
        base = ("empreinte", "statut", "publie_le", "en_vigueur_le", "publie_par", "cree_le")
        if obj is not None and obj.statut in DocumentJuridique.STATUTS_FIGES:
            return base + ("type", "version", "langue", "titre", "contenu", "requiert_acceptation", "resume_des_changements")
        return base

    def has_delete_permission(self, request, obj=None):
        if obj is not None and obj.statut in DocumentJuridique.STATUTS_FIGES:
            return False
        return super().has_delete_permission(request, obj)

    @admin.action(description="Publier les documents sélectionnés (version figée)")
    def publier_les_documents(self, request, queryset):
        for document in queryset:
            try:
                document.publier(par=request.user)
            except DocumentJuridiqueError as erreur:
                self.message_user(request, f"{document} : {erreur}", level=messages.ERROR)
            else:
                self.message_user(request, f"{document} : publié, en vigueur le {document.en_vigueur_le:%d/%m/%Y}.", level=messages.SUCCESS)

    def get_actions(self, request):
        actions = super().get_actions(request)
        actions.pop("delete_selected", None)       # la suppression en masse passerait outre la règle des versions publiées
        return actions

    @admin.action(description="Archiver les versions sélectionnées (elles ne sont plus en vigueur, mais se conservent)")
    def archiver_les_documents(self, request, queryset):
        for document in queryset:
            try:
                document.archiver()
            except DocumentJuridiqueError as erreur:
                self.message_user(request, f"{document} : {erreur}", level=messages.ERROR)
            else:
                self.message_user(request, f"{document} : archivé.", level=messages.SUCCESS)


@admin.register(AcceptationJuridique)
class AcceptationJuridiqueAdmin(admin.ModelAdmin):
    """Consultation seule des preuves d'acceptation : aucune création, modification ni suppression depuis l'administration."""
    list_display = ("identifiant_utilisateur", "document", "contexte", "acceptee_le", "client")
    list_filter = ("contexte", "document__type")
    readonly_fields = [champ.name for champ in AcceptationJuridique._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

