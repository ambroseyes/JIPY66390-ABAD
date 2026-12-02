"""Invitation par e-mail avec jeton à usage unique (décision D10).

Le jeton (256 bits) n'est jamais conservé : seul son hachage SHA-256 l'est. La personne invitée choisit son
propre mot de passe ; aucun mot de passe ne circule par e-mail. Un compte appartient à une seule agence (D2) :
une adresse qui a déjà un compte ne peut pas être invitée.
"""
import hashlib
import secrets

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from core.politiques import verifier_invitation
from core.scope import verrouiller_agence
from core.models import INVITABLE_ROLES, VALIDITE_INVITATION, Invitation, Membre

TAILLE_MAX_JETON = 100


class InvitationInvalideError(Exception):
    """Jeton inconnu, expiré, révoqué ou déjà utilisé : on ne distingue pas ces cas vis-à-vis de l'extérieur."""


class AdresseDejaUtiliseeError(Exception):
    pass


def hacher(jeton):
    return hashlib.sha256(jeton.encode("utf-8")).hexdigest()


def normaliser(email):
    return (email or "").strip().lower()


def adresse_deja_utilisee(email):
    user_model = get_user_model()
    return user_model.objects.filter(Q(email__iexact=email) | Q(username__iexact=email)).exists()


def inviter(*, organisation, email, role, invite_par):
    """Crée l'invitation et renvoie (invitation, jeton). Une invitation en attente pour la même adresse est annulée."""
    email = normaliser(email)
    if role not in {r.value for r in INVITABLE_ROLES}:
        raise ValueError(f"Rôle non invitable : {role!r}")
    if adresse_deja_utilisee(email):
        raise AdresseDejaUtiliseeError(email)
    jeton = secrets.token_urlsafe(32)
    now = timezone.now()
    with transaction.atomic():
        verrouiller_agence(organisation)        # D-SAAS-10 : deux invitations simultanées à la limite ne passent plus toutes les deux
        Invitation.objects.filter(organisation=organisation, email__iexact=email).en_attente().update(revoquee_le=now)   # d'abord : l'ancienne ne compte plus
        verifier_invitation(organisation)       # quota de places, si une règle est branchée (voir core.politiques) ; un refus annule la révocation
        invitation = Invitation.objects.create(
            organisation=organisation, email=email, role=role, jeton_hash=hacher(jeton),
            expire_le=now + VALIDITE_INVITATION, invite_par=invite_par)
    return invitation, jeton


def trouver_valide(jeton):
    if not jeton or len(jeton) > TAILLE_MAX_JETON:
        return None
    invitation = Invitation.objects.select_related("organisation").filter(jeton_hash=hacher(jeton)).first()
    return invitation if invitation is not None and invitation.est_valide() else None


def accepter(jeton, *, prenom, mot_de_passe):
    """Crée le compte dans l'agence invitante. ValidationError si le mot de passe est refusé : rien n'est consommé."""
    user_model = get_user_model()
    with transaction.atomic():
        invitation = trouver_valide(jeton)
        if invitation is None:
            raise InvitationInvalideError()
        # Consommation atomique : si deux demandes arrivent ensemble, une seule obtient la ligne.
        consommee = Invitation.objects.filter(pk=invitation.pk, utilisee_le__isnull=True, revoquee_le__isnull=True) \
            .update(utilisee_le=timezone.now())
        if not consommee:
            raise InvitationInvalideError()
        if adresse_deja_utilisee(invitation.email):
            raise AdresseDejaUtiliseeError(invitation.email)
        candidat = user_model(username=invitation.email, email=invitation.email, first_name=prenom)
        validate_password(mot_de_passe, user=candidat)  # ValidationError : la transaction est annulée, le lien reste valable
        user = user_model.objects.create_user(invitation.email, invitation.email, mot_de_passe, first_name=prenom)
        membre = Membre.objects.select_related("organisation").get(user=user)
        agence_vide = membre.organisation  # créée automatiquement avec le compte
        membre.organisation, membre.role = invitation.organisation, invitation.role
        membre.save()
        agence_vide.delete()
    return user, invitation
