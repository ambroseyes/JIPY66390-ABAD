"""Fabriques communes aux tests des transformations de compte (mots de passe générés à l'exécution)."""
import secrets

from django.apps import apps
from django.contrib.auth import get_user_model

from core.invitations import inviter
from core.models import Membre, Organisation, RattacheAUneAgence, Role
from tests.factories import make


def mot_de_passe() -> str:
    return secrets.token_urlsafe(16)


def creer_compte(nom: str):
    """Un compte et son agence personnelle (créée par le signal), dont il est le gérant."""
    user = get_user_model().objects.create_user(nom, f"{nom}@x.fr", mot_de_passe())
    return get_user_model().objects.get(pk=user.pk)


def agence_de(user) -> Organisation:
    return Membre.objects.filter(user=user).order_by("pk").first().organisation


def ajouter_membre(organisation: Organisation, nom: str, role: str = Role.COLLABORATEUR):
    user = creer_compte(nom)
    personnelle = agence_de(user)
    Membre.objects.filter(user=user).update(organisation=organisation, role=role)
    # Seule l'agence personnelle laissée vide est supprimée : balayer toutes les agences sans membre emporterait aussi celles que d'autres
    # tests (concurrence, sous PostgreSQL) laissent derrière eux, et que des journaux protégés référencent.
    Organisation.objects.filter(pk=personnelle.pk, membres__isnull=True).delete()
    return get_user_model().objects.get(pk=user.pk)


def inviter_dans(organisation: Organisation, gerant, email: str, role: str = Role.COLLABORATEUR):
    return inviter(organisation=organisation, email=email, role=role, invite_par=gerant)


def modeles_d_agence():
    return [m for m in apps.get_models() if issubclass(m, RattacheAUneAgence) and not m._meta.abstract]


def compteurs_metier() -> dict:
    """Nombre de lignes de chaque modèle rattaché à une agence : le « avant / après » des tests de préservation."""
    return {m._meta.label: m._base_manager.count() for m in modeles_d_agence()}


def semer_donnees(user) -> list:
    """Quelques fiches métier (biens, locataires, propriétaires, mouvement immuable) du compte."""
    from md_locative.models import (
        FICHE_BIEN_LOCATIVE_locat,
        FICHE_LOCATAIRE_locat,
        FICHE_PROPRIETAIRE_locat,
        MouvementLoyer,
    )
    return [make(modele, user) for modele in (FICHE_PROPRIETAIRE_locat, FICHE_LOCATAIRE_locat, FICHE_BIEN_LOCATIVE_locat, MouvementLoyer)]
