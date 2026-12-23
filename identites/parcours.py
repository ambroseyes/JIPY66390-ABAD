"""Suites d'un retour de fournisseur : connexion ou création (ici), liaison et ré-authentification (module `liaison`)."""
import secrets
from datetime import timedelta

from django.contrib import messages
from django.db import IntegrityError, transaction
from django.shortcuts import redirect
from django.utils import timezone

from identites import comptes, flux, liaison, session
from identites import type_compte as types
from identites.erreurs import ErreurFederation
from identites.journal import consigner
from identites.models import (
    FluxAuthentification,
    IdentiteExterne,
    Intention,
    Resultat,
    TypeEvenement,
)
from identites.profil import Profil

CLE_INSCRIPTION = "identites_inscription"
CLE_TYPE = "type_compte"
DUREE_INSCRIPTION = timedelta(minutes=15)
MESSAGE_FUSION = ("Un compte existe déjà avec cette adresse e-mail. Pour votre sécurité, nous ne le relions pas automatiquement : "
                  "connectez-vous avec votre méthode habituelle, puis liez %s depuis Mon compte > Méthodes de connexion.")


def suivre(request, fournisseur, donnees: flux.FluxConsomme, profil: Profil):
    if donnees.intention == Intention.CONNEXION:
        return _connexion(request, fournisseur, profil)
    return liaison.terminer(request, fournisseur, donnees, profil)


def _connexion(request, fournisseur, profil: Profil):
    identite = IdentiteExterne.objects.select_related("user").filter(fournisseur=profil.fournisseur, sujet=profil.sujet).first()
    if identite is not None:
        return _connecter(request, identite, profil)
    # Une adresse que le fournisseur ne certifie pas n'est jamais comparée aux comptes : sinon la réponse révélerait qu'un compte la porte.
    existant = comptes.compte_portant_cet_email(profil.email) if profil.email_verifie else None
    if existant is not None:
        consigner(TypeEvenement.FUSION_REFUSEE, Resultat.REFUS, request=request, fournisseur=profil.fournisseur, user=existant,
                  sujet=profil.sujet, code="email_deja_utilise")
        messages.error(request, MESSAGE_FUSION % fournisseur.libelle)
        return redirect("accounts_login")
    if not comptes.inscription_ouverte():
        raise ErreurFederation("inscription_fermee")
    _garder_inscription(request, profil)
    return redirect("identites_inscription")


def _connecter(request, identite: IdentiteExterne, profil: Profil):
    if not identite.user.is_active:
        raise ErreurFederation("compte_inactif")
    # Le sujet fait foi : l'e-mail connu se met à jour sans aucun effet sur le compte (ni son e-mail, ni ses droits).
    IdentiteExterne.objects.filter(pk=identite.pk).update(email=profil.email, email_verifie=profil.email_verifie, derniere_utilisation=timezone.now())
    consigner(TypeEvenement.CONNEXION, Resultat.SUCCES, request=request, fournisseur=profil.fournisseur, user=identite.user, sujet=profil.sujet)
    return session.ouvrir(request, identite.user, profil.fournisseur)


def _garder_inscription(request, profil: Profil) -> None:
    """Le profil vérifié attend côté serveur l'acceptation des CGU ; la session ne garde qu'un jeton à usage unique."""
    jeton = secrets.token_urlsafe(32)
    maintenant = timezone.now()
    FluxAuthentification.objects.create(
        empreinte_state=flux.empreinte(jeton), fournisseur=profil.fournisseur, intention=Intention.CONNEXION,
        expire_le=maintenant, utilise_le=maintenant, inscription={**profil.en_dict(), CLE_TYPE: types.retirer(request)}, inscription_expire_le=maintenant + DUREE_INSCRIPTION)
    request.session[CLE_INSCRIPTION] = jeton


def inscription_en_attente(request) -> FluxAuthentification | None:
    jeton = request.session.get(CLE_INSCRIPTION)
    if not jeton:
        return None
    return FluxAuthentification.objects.filter(
        empreinte_state=flux.empreinte(jeton), inscription__isnull=False, inscription_consommee=False,
        inscription_expire_le__gt=timezone.now()).first()


def consommer_inscription(request, attente: FluxAuthentification, acceptation: dict):
    """Crée le compte une seule fois (consommation et création dans la même transaction) ; renvoie (utilisateur, profil)."""
    donnees = dict(attente.inscription)
    type_compte = types.normaliser(donnees.pop(CLE_TYPE, ""))
    profil = Profil(**donnees)
    try:
        with transaction.atomic():
            if FluxAuthentification.objects.filter(pk=attente.pk, inscription_consommee=False).update(inscription_consommee=True) != 1:
                raise ErreurFederation("rejeu")
            user = comptes.creer_compte(profil, acceptation, type_compte)
    except IntegrityError:
        raise ErreurFederation("etat_invalide") from None     # identité créée entre-temps ailleurs : rien n'est écrit
    request.session.pop(CLE_INSCRIPTION, None)
    consigner(TypeEvenement.INSCRIPTION, Resultat.SUCCES, request=request, fournisseur=profil.fournisseur, user=user, sujet=profil.sujet)
    return user, profil
