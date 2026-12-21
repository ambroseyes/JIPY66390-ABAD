"""Création d'un compte à partir d'une identité externe vérifiée, et recherche d'un compte déjà existant pour la même adresse.

Un compte fédéré n'a pas de mot de passe utilisable et pas de formulaire d'inscription complet : l'identifiant technique est aléatoire,
l'e-mail n'est porté par le compte que si le fournisseur le certifie. Le reste du profil se complète au fil de l'usage.
"""
import importlib
import importlib.util
import uuid

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q

from core.acceptations import enregistrer_acceptation
from core.models import AcceptationJuridique, DocumentJuridique
from core.services import creer_organisation_pour
from identites.models import IdentiteExterne
from identites.profil import Profil


def compte_portant_cet_email(email: str):
    """Un compte dont l'e-mail ou l'identifiant est cette adresse (certifiée ou non) : jamais une raison de fusionner."""
    if not email:
        return None
    return get_user_model().objects.filter(Q(email__iexact=email) | Q(username__iexact=email)).order_by("pk").first()


def inscription_ouverte() -> bool:
    return bool(settings.PUBLIC_SIGNUP) and DocumentJuridique.en_vigueur("cgu") is not None


def _assurer_profil(user) -> None:
    """Point d'accroche vers le profil progressif : `profils.services.assurer_profil(user)` s'il existe (branche feat/profil-progressif), sinon rien."""
    if importlib.util.find_spec("profils") is None:
        return
    importlib.import_module("profils.services").assurer_profil(user)


def creer_compte(profil: Profil, acceptation: dict):
    """Utilisateur, identité, preuve d'acceptation des CGU et agence : tout ou rien. `AcceptationRefusee` annule le tout."""
    with transaction.atomic():
        user = get_user_model()(username=f"fed-{uuid.uuid4().hex[:24]}", email=profil.email if profil.email_verifie else "",
                                first_name=profil.prenom, last_name=profil.nom)
        user.set_unusable_password()
        user.save()
        IdentiteExterne.objects.create(user=user, fournisseur=profil.fournisseur, sujet=profil.sujet, email=profil.email,
                                       email_verifie=profil.email_verifie)
        enregistrer_acceptation(user, contexte=AcceptationJuridique.SIGNUP, **acceptation)
        creer_organisation_pour(user)
        _assurer_profil(user)
    return user
