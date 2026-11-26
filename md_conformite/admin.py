from django.contrib import admin

from md_conformite.models import RegleConformite


@admin.register(RegleConformite)
class RegleConformiteAdmin(admin.ModelAdmin):
    """Saisie de la matrice par l'administration : un brouillon se modifie, une règle validée ne se modifie plus."""
    list_display = ("code", "version", "profil", "statut", "fictive", "valide_du", "valide_au")
    list_filter = ("statut", "fictive")
    search_fields = ("code", "intitule")

    @staticmethod
    def _statut_en_base(obj):
        """Le statut ENREGISTRÉ : celui de l'objet en mémoire peut être la tentative de saisie d'un formulaire refusé."""
        if obj is None or obj.pk is None:
            return None
        return RegleConformite.objects.filter(pk=obj.pk).values_list("statut", flat=True).first()

    def get_readonly_fields(self, request, obj=None):
        statut = self._statut_en_base(obj)
        if statut in (None, RegleConformite.BROUILLON):
            return ()
        fixes = [f.name for f in obj._meta.concrete_fields if f.name not in RegleConformite.CHAMPS_LIBRES]
        return fixes if statut == RegleConformite.VALIDEE else fixes + ["statut"]

    def has_delete_permission(self, request, obj=None):
        if self._statut_en_base(obj) not in (None, RegleConformite.BROUILLON):
            return False
        return super().has_delete_permission(request, obj)
