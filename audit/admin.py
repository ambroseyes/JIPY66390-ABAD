from django.contrib import admin

from audit.models import AuditEvent


@admin.register(AuditEvent)
class AuditEventAdmin(admin.ModelAdmin):
    """Lecture seule : ni ajout, ni modification, ni suppression depuis l'administration."""

    list_display = ("horodatage", "action", "resultat", "acteur_id", "organisation_id", "objet_type", "objet_id")
    list_filter = ("action", "resultat")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
