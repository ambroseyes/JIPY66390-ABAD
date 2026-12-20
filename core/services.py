"""Accès à l'organisation d'un utilisateur et reprise des comptes existants."""
from django.contrib.auth import get_user_model
from django.db import transaction

from core import agence_active
from core.models import Membre, Organisation, Role


def nom_par_defaut(user):
    return f"Agence de {user.get_full_name() or user.get_username()}"


def creer_organisation_pour(user):
    """Crée l'organisation d'un compte et l'en fait le gérant. À n'appeler que s'il n'en a pas."""
    with transaction.atomic():
        organisation = Organisation.objects.create(nom=nom_par_defaut(user))
        return Membre.objects.create(user=user, organisation=organisation, role=Role.GERANT)


def organisation_de(user):
    """L'organisation de l'utilisateur, ou None (anonyme, ou compte sans membre)."""
    if user is None or not getattr(user, "is_authenticated", False):
        return None
    membre = agence_active.adhesion_active(user).select_related("organisation").first()
    return membre.organisation if membre else None


def activer_agence(user, organisation_id):
    """Choisit l'agence active de `user` pour la suite de la requête (une agence sans adhésion ne donne rien)."""
    agence_active.activer(user, organisation_id)


def adhesions_de(user):
    """Toutes les adhésions du compte, la plus ancienne d'abord, avec leur agence."""
    return list(Membre.objects.filter(user=user).select_related("organisation").order_by("pk"))


def reprise_des_comptes():
    """Donne une organisation à chaque compte qui n'en a pas ; renvoie le nombre de comptes traités. Rejouable."""
    orphelins = get_user_model().objects.filter(membre__isnull=True)
    count = 0
    for user in orphelins:
        creer_organisation_pour(user)
        count += 1
    return count
