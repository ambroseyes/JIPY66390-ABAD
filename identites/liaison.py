"""Liaison, déliaison et ré-authentification d'un compte déjà connecté.

Opérations sensibles : chacune exige une authentification récente du compte (mot de passe ou méthode déjà liée) et laisse une trace dans le journal.
Un compte ne perd jamais sa dernière méthode de connexion.
"""
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.shortcuts import redirect
from django.utils import timezone

from identites import reauth
from identites.erreurs import ErreurFederation
from identites.journal import consigner
from identites.models import IdentiteExterne, Intention, Resultat, TypeEvenement

REFUS = {
    "reauth_requise": "Pour votre sécurité, confirmez d'abord que c'est bien vous (mot de passe ou méthode déjà liée), puis recommencez.",
    "deja_liee": "Cette méthode est déjà liée à votre compte.",
    "deja_liee_ailleurs": "Ce compte %s est déjà utilisé par un autre compte. Il n'a pas été lié.",
    "fournisseur_deja_lie": "Un autre compte %s est déjà lié au vôtre. Déliez-le d'abord si vous voulez le remplacer.",
    "derniere_methode": "C'est votre seule méthode de connexion : ajoutez-en une autre (ou un mot de passe) avant de la retirer.",
    "inconnue": "Cette méthode n'est pas liée à votre compte.",
}


def methodes_restantes(user, sans: str | None = None) -> int:
    """Nombre de façons de se connecter : mot de passe utilisable + identités externes (hors `sans`)."""
    identites = IdentiteExterne.objects.filter(user=user)
    if sans:
        identites = identites.exclude(fournisseur=sans)
    return identites.count() + (1 if user.has_usable_password() else 0)


def _refuser(request, type_, fournisseur, user, code, sujet=""):
    consigner(type_, Resultat.REFUS, request=request, fournisseur=fournisseur.code, user=user, sujet=sujet, code=code)
    texte = REFUS[code]
    messages.error(request, texte % fournisseur.libelle if "%s" in texte else texte)
    return redirect("identites_methodes")


def terminer(request, fournisseur, donnees, profil):
    """Fin d'un aller-retour de liaison ou de ré-authentification : le navigateur doit être celui du compte qui l'a demandé."""
    user = request.user
    if not user.is_authenticated or user.pk != donnees.user_id:
        raise ErreurFederation("session_differente")
    if donnees.intention == Intention.REAUTH:
        return _verifier(request, fournisseur, user, profil)
    return _lier(request, fournisseur, user, profil)


def _verifier(request, fournisseur, user, profil):
    if not IdentiteExterne.objects.filter(user=user, fournisseur=profil.fournisseur, sujet=profil.sujet).exists():
        consigner(TypeEvenement.REAUTH, Resultat.REFUS, request=request, fournisseur=profil.fournisseur, user=user, sujet=profil.sujet,
                  code="autre_identite")
        raise ErreurFederation("autre_identite")
    reauth.marquer(request)
    consigner(TypeEvenement.REAUTH, Resultat.SUCCES, request=request, fournisseur=profil.fournisseur, user=user, sujet=profil.sujet)
    messages.success(request, "Vérification faite : vous pouvez modifier vos méthodes de connexion.")
    return redirect("identites_methodes")


def _lier(request, fournisseur, user, profil):
    if not reauth.est_recente(request):
        return _refuser(request, TypeEvenement.LIAISON_REFUSEE, fournisseur, user, "reauth_requise", profil.sujet)
    existante = IdentiteExterne.objects.filter(fournisseur=profil.fournisseur, sujet=profil.sujet).first()
    if existante is not None:
        code = "deja_liee" if existante.user_id == user.pk else "deja_liee_ailleurs"
        return _refuser(request, TypeEvenement.LIAISON_REFUSEE, fournisseur, user, code, profil.sujet)
    if IdentiteExterne.objects.filter(user=user, fournisseur=profil.fournisseur).exists():
        return _refuser(request, TypeEvenement.LIAISON_REFUSEE, fournisseur, user, "fournisseur_deja_lie", profil.sujet)
    try:
        with transaction.atomic():
            IdentiteExterne.objects.create(user=user, fournisseur=profil.fournisseur, sujet=profil.sujet, email=profil.email,
                                           email_verifie=profil.email_verifie, derniere_utilisation=timezone.now())
    except IntegrityError:                                 # liée ailleurs entre la vérification et l'écriture
        return _refuser(request, TypeEvenement.LIAISON_REFUSEE, fournisseur, user, "deja_liee_ailleurs", profil.sujet)
    consigner(TypeEvenement.LIAISON, Resultat.SUCCES, request=request, fournisseur=profil.fournisseur, user=user, sujet=profil.sujet)
    messages.success(request, f"{fournisseur.libelle} est maintenant lié à votre compte.")
    return redirect("identites_methodes")


def delier(request, user, fournisseur):
    """Retire une identité externe. Le compte est verrouillé pendant le calcul : deux retraits simultanés ne peuvent pas vider ses méthodes."""
    if not reauth.est_recente(request):
        return _refuser(request, TypeEvenement.DELIAISON_REFUSEE, fournisseur, user, "reauth_requise")
    with transaction.atomic():
        get_user_model().objects.select_for_update().get(pk=user.pk)
        identite = IdentiteExterne.objects.filter(user=user, fournisseur=fournisseur.code).first()
        if identite is None:
            return _refuser(request, TypeEvenement.DELIAISON_REFUSEE, fournisseur, user, "inconnue")
        if methodes_restantes(user, sans=fournisseur.code) < 1:
            return _refuser(request, TypeEvenement.DELIAISON_REFUSEE, fournisseur, user, "derniere_methode", identite.sujet)
        sujet = identite.sujet
        identite.delete()
    consigner(TypeEvenement.DELIAISON, Resultat.SUCCES, request=request, fournisseur=fournisseur.code, user=user, sujet=sujet)
    messages.success(request, f"{fournisseur.libelle} n'est plus lié à votre compte.")
    return redirect("identites_methodes")
