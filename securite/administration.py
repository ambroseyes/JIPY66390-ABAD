"""Administration Django : deny by default, bornée au périmètre, actions groupées encadrées, ré-authentification, journal.

Appliqué à CHAQUE ModelAdmin enregistré au démarrage (securiser_site), sans dépendre de l'URL de montage de l'administration :
  - un modèle n'est accessible aux membres du personnel non super-utilisateurs que s'il figure dans MODELES_PERSONNEL_AUTORISES
    (référentiels de la plateforme, sans donnée d'agence) ; tous les autres, dont les fiches des agences, les comptes et les groupes,
    sont réservés aux super-utilisateurs ; leur QuerySet est vide pour tout autre compte ;
  - les relations (autocomplétion, listes déroulantes) passent par les mêmes contrôles : elles ne divulguent rien de plus ;
  - l'administration entière exige le second facteur quand SECURITE_MFA_ADMIN_OBLIGATOIRE est vrai (AdminSite.has_permission) ;
  - toute écriture sensible (suppression, action groupée, modification d'un compte) exige une ré-authentification récente ;
  - toute écriture est journalisée dans la piste d'audit.
"""
from django.conf import settings
from django.contrib import admin
from django.contrib.admin.models import ADDITION, CHANGE, DELETION
from django.http import HttpResponseRedirect
from django.urls import reverse
from django.utils.http import urlencode

from identites import reauth
from securite import mfa
from securite.journal import Action, consigner

# Référentiels de la plateforme, sans donnée d'agence : les seuls modèles ouverts au personnel non super-utilisateur (permissions Django comprises).
MODELES_PERSONNEL_AUTORISES = frozenset({"core.documentjuridique", "md_conformite.regleconformite"})
MODELES_SENSIBLES = frozenset({"auth.user", "auth.group", "auth.permission"})
LIBELLES_OPERATION = {ADDITION: "ajout", CHANGE: "modification", DELETION: "suppression"}


def _est_superutilisateur(request) -> bool:
    return bool(request.user.is_active and request.user.is_superuser)


def _ouvert_au_personnel(modele) -> bool:
    return modele._meta.label_lower in MODELES_PERSONNEL_AUTORISES


def adresse_de_reauthentification(request) -> str:
    return f"{reverse('securite:reauthentifier')}?{urlencode({'next': request.get_full_path()})}"


class AdministrationSecuriseeMixin:
    """Ajouté en tête de chaque ModelAdmin (voir securiser_site)."""

    def _autorise(self, request) -> bool:
        return _est_superutilisateur(request) or _ouvert_au_personnel(self.model)

    def has_module_permission(self, request):
        return self._autorise(request) and super().has_module_permission(request)

    def has_view_permission(self, request, obj=None):
        return self._autorise(request) and super().has_view_permission(request, obj)

    def has_add_permission(self, request):
        return self._autorise(request) and super().has_add_permission(request)

    def has_change_permission(self, request, obj=None):
        return self._autorise(request) and super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        return self._autorise(request) and super().has_delete_permission(request, obj)

    def get_queryset(self, request):
        base = super().get_queryset(request)
        return base if self._autorise(request) else base.none()

    def get_actions(self, request):
        actions = super().get_actions(request)
        if not _est_superutilisateur(request):
            actions.pop("delete_selected", None)       # la suppression en masse reste réservée aux super-utilisateurs
        return actions

    # --- ré-authentification des opérations sensibles -------------------------------------------------------------------
    def _reauthentification_requise(self, request) -> bool:
        if not getattr(settings, "SECURITE_ADMIN_REAUTH_OBLIGATOIRE", False) or request.method != "POST":
            return False
        return not reauth.est_recente(request)

    def _exiger_reauth(self, request, sensible: bool):
        if sensible and self._reauthentification_requise(request):
            return HttpResponseRedirect(adresse_de_reauthentification(request))
        return None

    def changelist_view(self, request, extra_context=None):
        action_groupee = request.method == "POST" and "action" in request.POST
        refus = self._exiger_reauth(request, action_groupee)
        if refus is not None:
            return refus
        if action_groupee:
            consigner(Action.ACTION_ADMINISTRATION, request=request, objet_type=self.model._meta.label_lower,
                      details={"operation": "action_groupee", "action": str(request.POST.get("action", ""))[:60],
                               "nombre": len(request.POST.getlist("_selected_action"))})
        return super().changelist_view(request, extra_context)

    def delete_view(self, request, object_id, extra_context=None):
        refus = self._exiger_reauth(request, True)
        return refus if refus is not None else super().delete_view(request, object_id, extra_context)

    def changeform_view(self, request, object_id=None, form_url="", extra_context=None):
        refus = self._exiger_reauth(request, self.model._meta.label_lower in MODELES_SENSIBLES)
        return refus if refus is not None else super().changeform_view(request, object_id, form_url, extra_context)

    # --- journal ----------------------------------------------------------------------------------------------------
    def _consigner(self, request, operation, objet, champs=None):
        details = {"operation": operation}
        if champs:
            details["champs"] = sorted(str(c) for c in champs)      # noms des champs modifiés, jamais leurs valeurs
        consigner(Action.ACTION_ADMINISTRATION, request=request, objet_type=self.model._meta.label_lower, objet_id=objet.pk, details=details)

    def log_addition(self, request, obj, message):
        self._consigner(request, "ajout", obj)
        return super().log_addition(request, obj, message)

    def log_change(self, request, obj, message):
        champs = [c for item in message if isinstance(item, dict) for c in item.get("changed", {}).get("fields", [])] if isinstance(message, list) else []
        self._consigner(request, "modification", obj, champs)
        return super().log_change(request, obj, message)

    def log_deletions(self, request, queryset):
        for obj in queryset:
            self._consigner(request, "suppression", obj)
        return super().log_deletions(request, queryset)


def _securiser_modele_admin(site, modele, instance):
    classe = type(instance)
    if issubclass(classe, AdministrationSecuriseeMixin):
        return
    site.unregister(modele)
    nouvelle = type(classe.__name__, (AdministrationSecuriseeMixin, classe), {"__module__": classe.__module__})
    site.register(modele, nouvelle)


def _exiger_mfa_pour_site(site):
    """AdminSite.has_permission : sans second facteur vérifié, aucune vue d'administration (index, modèles, autocomplétion), quelle que soit l'URL."""
    original = site.has_permission

    def has_permission(request):
        if not original(request):
            return False
        if getattr(settings, "SECURITE_MFA_ADMIN_OBLIGATOIRE", False) and not mfa.est_verifie(request):
            return False
        return True

    site.has_permission = has_permission


def securiser_site(site):
    """Idempotent. À appeler après l'auto-découverte des administrations (AppConfig.ready de `securite`, placé en dernier)."""
    if getattr(site, "_securisee", False):
        return
    for modele, instance in list(site._registry.items()):
        _securiser_modele_admin(site, modele, instance)
    _exiger_mfa_pour_site(site)
    site._securisee = True
