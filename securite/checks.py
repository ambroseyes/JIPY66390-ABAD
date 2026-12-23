"""Contrôles de déploiement (`manage.py check --deploy`) : second facteur de l'administration."""
from django.conf import settings
from django.core.checks import Error, Tags, Warning, register
from django.db import DatabaseError


@register(Tags.security, deploy=True)
def verifier_mfa_administration(app_configs, **kwargs):
    problemes = []
    if not getattr(settings, "SECURITE_MFA_ADMIN_OBLIGATOIRE", False):
        problemes.append(Error("Le second facteur de l'administration n'est pas obligatoire.",
                               hint="Laissez DJANGO_MFA_ADMIN_OBLIGATOIRE à sa valeur par défaut (true) hors développement.", id="securite.E001"))
    if not getattr(settings, "SECURITE_ADMIN_REAUTH_OBLIGATOIRE", False):
        problemes.append(Error("La ré-authentification des opérations d'administration sensibles n'est pas obligatoire.",
                               hint="Laissez DJANGO_ADMIN_REAUTH_OBLIGATOIRE à sa valeur par défaut (true) hors développement.", id="securite.E002"))
    return problemes + _comptes_sans_mfa()


def _comptes_sans_mfa():
    from securite import mfa

    try:
        sans_mfa = list(mfa.comptes_privilegies_sans_mfa().values_list("pk", flat=True)[:50])
    except DatabaseError:
        return [Warning("Base inaccessible : les comptes privilégiés sans second facteur n'ont pas pu être comptés.", id="securite.W002")]
    if not sans_mfa:
        return []
    return [Warning(f"{len(sans_mfa)} compte(s) privilégié(s) actif(s) sans second facteur (identifiants : {sans_mfa}). "
                    "Ils seront renvoyés vers l'enrôlement à leur prochaine ouverture de l'administration.",
                    hint="Chaque compte is_staff / is_superuser doit enrôler son second facteur avant la mise en production.", id="securite.W001")]
