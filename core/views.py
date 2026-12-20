"""Gestion de l'équipe : invitation par e-mail, révocation, acceptation (décisions D9 et D10)."""
import logging
from smtplib import SMTPException

from django.conf import settings
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.db import DatabaseError
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST

from audit.models import Action
from audit.services import record
from core import invitations, members, roles_agence
from core.agence_active import CLE_SESSION_AGENCE
from core.forms import AcceptationForm, InvitationForm, RoleForm
from core.http import forbidden
from core.models import (
    VALIDITE_INVITATION,
    Invitation,
    Membre,
    Permission,
    Role,
    RoleDefini,
)
from core.pannes import MESSAGE_INDISPONIBLE, sans_panne_de_base
from core.permissions import gerant_requis
from core.politiques import InvitationRefuseeError
from core.services import organisation_de

logger = logging.getLogger(__name__)
sans_panne = sans_panne_de_base(logger)


def _comptes_multi_agences(organisation):
    """Identifiants des comptes de l'agence qui appartiennent aussi à une autre agence."""
    return set(Membre.objects.filter(user__in=Membre.objects.filter(organisation=organisation).values("user_id"))
               .exclude(organisation=organisation).values_list("user_id", flat=True))


def _page_equipe(request, form, status=200, erreur=None):
    organisation = organisation_de(request.user)
    return render(request, "core/equipe.html", {
        "nav_actif": "equipe", "organisation": organisation, "form": form, "erreur": erreur, "roles": Role.choices,
        "roles_agence": RoleDefini.objects.filter(organisation=organisation, systeme=False).order_by("nom"),
        "membres": Membre.objects.filter(organisation=organisation).select_related("user").order_by("id"),
        "comptes_multi_agences": _comptes_multi_agences(organisation),
        "invitations": Invitation.objects.filter(organisation=organisation).en_attente(),
    }, status=status)


@gerant_requis
def equipe_membres(request):
    return _page_equipe(request, InvitationForm())


def _envoyer(request, invitation, jeton):
    lien = request.build_absolute_uri(reverse("equipe_accepter_invitation", args=[jeton]))
    jours = VALIDITE_INVITATION.days
    send_mail(
        subject=f"Invitation à rejoindre l'agence {invitation.organisation.nom} sur XXL-IMMO",
        message=(
            f"Bonjour,\n\nVous êtes invité(e) à rejoindre l'agence « {invitation.organisation.nom} » sur XXL-IMMO.\n\n"
            f"Pour créer votre accès et choisir votre mot de passe, ouvrez ce lien (valable {jours} jours, "
            f"utilisable une seule fois) :\n{lien}\n\n"
            "Aucun mot de passe ne vous est envoyé par e-mail : vous choisirez le vôtre.\n"
            "Si vous n'attendiez pas cette invitation, ignorez simplement ce message."
        ),
        from_email=settings.DEFAULT_FROM_EMAIL, recipient_list=[invitation.email], fail_silently=False)


@gerant_requis
@require_POST
def equipe_inviter(request):
    form = InvitationForm(request.POST)
    if not form.is_valid():
        return _page_equipe(request, form)
    organisation = organisation_de(request.user)
    try:
        invitation, jeton = invitations.inviter(
            organisation=organisation, email=form.cleaned_data["email"], role=form.cleaned_data["role"],
            invite_par=request.user)
    except InvitationRefuseeError as refus:
        form.add_error(None, str(refus))
        return _page_equipe(request, form)
    except invitations.DejaMembreError:
        form.add_error(None, "Cette personne est déjà membre de votre agence.")
        return _page_equipe(request, form)
    except DatabaseError:
        logger.exception("invitation : base de données indisponible")
        # Réponse minimale : la page d'équipe interroge elle aussi la base, qui est justement indisponible.
        return HttpResponse(MESSAGE_INDISPONIBLE, status=503, content_type="text/plain; charset=utf-8", headers={"Retry-After": "30"})
    try:
        _envoyer(request, invitation, jeton)
    except (SMTPException, OSError):
        logger.exception("envoi de l'invitation %s impossible", invitation.pk)
        Invitation.objects.filter(pk=invitation.pk).update(revoquee_le=timezone.now())
        form.add_error(None, "L'e-mail n'a pas pu être envoyé ; l'invitation a été annulée. Réessayez plus tard.")
        return _page_equipe(request, form)
    record(Action.INVITATION_ENVOYEE, request=request, objet_type="invitation", objet_id=invitation.pk,
           details={"role": invitation.role})
    messages.success(request, "Invitation envoyée.")
    return redirect("equipe_membres")


@gerant_requis
@require_POST
def equipe_revoquer_invitation(request, pk):
    invitation = get_object_or_404(Invitation.objects.en_attente(), pk=pk, organisation=organisation_de(request.user))
    Invitation.objects.filter(pk=invitation.pk).update(revoquee_le=timezone.now())
    record(Action.INVITATION_REVOQUEE, request=request, objet_type="invitation", objet_id=invitation.pk)
    messages.success(request, "Invitation révoquée.")
    return redirect("equipe_membres")


MESSAGE_PLUSIEURS_AGENCES = ("Ce compte appartient à plusieurs agences : le désactiver couperait aussi les autres. "
                             "Retirez-le de votre agence : il garde son compte et ses autres accès.")
MESSAGE_DERNIER_GERANT = "Impossible : ce membre est le dernier gérant actif de l'agence. Nommez d'abord un autre gérant."


def _membre_de_mon_agence(request, pk):
    return get_object_or_404(Membre.objects.select_related("user"), pk=pk, organisation=organisation_de(request.user))


@gerant_requis
@require_POST
def equipe_changer_role(request, pk):
    membre = _membre_de_mon_agence(request, pk)
    form = RoleForm(request.POST)
    if not form.is_valid():
        return _page_equipe(request, InvitationForm(), erreur="Rôle invalide.")
    try:
        changement = members.changer_role(membre.pk, form.cleaned_data["role"])
    except Membre.DoesNotExist:  # supprimé entre la vérification et le service
        raise Http404 from None
    except members.DernierGerantError:
        return _page_equipe(request, InvitationForm(), erreur=MESSAGE_DERNIER_GERANT)
    if changement is not None:
        ancien, nouveau = changement
        record(Action.ROLE_MODIFIE, request=request, objet_type="membre", objet_id=membre.pk,
               details={"ancien_role": ancien, "nouveau_role": nouveau})
        messages.success(request, "Rôle modifié.")
    return redirect("equipe_membres")


@gerant_requis
@require_POST
def equipe_desactiver_membre(request, pk):
    membre = _membre_de_mon_agence(request, pk)
    try:
        changed = members.desactiver(membre.pk, acteur=request.user)
    except Membre.DoesNotExist:
        raise Http404 from None
    except members.AutoDesactivationError:
        return _page_equipe(request, InvitationForm(), erreur="Vous ne pouvez pas désactiver votre propre accès.")
    except members.DernierGerantError:
        return _page_equipe(request, InvitationForm(), erreur=MESSAGE_DERNIER_GERANT)
    except members.CompteMultiAgenceError:
        messages.error(request, MESSAGE_PLUSIEURS_AGENCES)
        return redirect("equipe_membres")
    if changed:
        record(Action.MEMBRE_DESACTIVE, request=request, objet_type="membre", objet_id=membre.pk)
        messages.success(request, "Accès désactivé : le compte et les fiches de ce membre sont conservés.")
    return redirect("equipe_membres")


@sans_panne
@gerant_requis
@require_POST
def equipe_retirer_membre(request, pk):
    membre = _membre_de_mon_agence(request, pk)
    try:
        organisation = members.retirer(membre.pk, acteur=request.user)
    except Membre.DoesNotExist:
        raise Http404 from None
    except members.AutoDesactivationError:
        return _page_equipe(request, InvitationForm(), erreur="Vous ne pouvez pas vous retirer vous-même de l'agence.")
    except members.DernierGerantError:
        return _page_equipe(request, InvitationForm(), erreur=MESSAGE_DERNIER_GERANT)
    record(Action.MEMBRE_DESACTIVE, request=request, objet_type="membre", objet_id=membre.pk,
           details={"retire_de_l_agence": organisation.pk})
    messages.success(request, "Membre retiré de l'agence : son compte et ses autres accès sont conservés.")
    return redirect("equipe_membres")


@gerant_requis
@require_POST
def equipe_reactiver_membre(request, pk):
    membre = _membre_de_mon_agence(request, pk)
    try:
        reactivated = members.reactiver(membre.pk)
    except Membre.DoesNotExist:
        raise Http404 from None
    if reactivated:
        record(Action.MEMBRE_REACTIVE, request=request, objet_type="membre", objet_id=membre.pk)
        messages.success(request, "Accès réactivé.")
    return redirect("equipe_membres")


def _accepter_connecte(request, jeton, invitation):
    """Un compte connecté rejoint l'agence invitante : seulement avec l'adresse invitée, et seulement s'il confirme (POST)."""
    adresse = invitations.normaliser(request.user.email) or invitations.normaliser(request.user.get_username())
    if adresse != invitation.email:
        return forbidden(request, "Cette invitation est destinée à une autre adresse. Déconnectez-vous puis ouvrez le lien avec la bonne adresse.")
    if request.method != "POST":
        return render(request, "core/rejoindre_agence.html", {"organisation": invitation.organisation, "role": invitation.get_role_display()})
    try:
        adhesion, acceptee = invitations.accepter_pour_compte_existant(jeton, request.user)
    except invitations.InvitationInvalideError:
        return _invitation_invalide(request)
    except invitations.AutreAdresseError:
        return forbidden(request, "Cette invitation est destinée à une autre adresse.")
    request.session[CLE_SESSION_AGENCE] = adhesion.organisation_id
    record(Action.INVITATION_ACCEPTEE, request=request, objet_type="invitation", objet_id=acceptee.pk, details={"role": acceptee.role, "compte_existant": True})
    messages.success(request, f"Vous avez rejoint l'agence {adhesion.organisation.nom}.")
    return redirect("index_annones")


def _invitation_invalide(request):
    return render(request, "core/invitation_invalide.html", status=404)


@sans_panne
def equipe_accepter_invitation(request, jeton):
    invitation = invitations.trouver_valide(jeton)
    if invitation is None:
        return _invitation_invalide(request)
    if request.user.is_authenticated:
        return _accepter_connecte(request, jeton, invitation)
    if invitations.adresse_deja_utilisee(invitation.email):
        return render(request, "core/accepter_invitation_connexion.html", {"organisation": invitation.organisation})
    if request.method != "POST":
        return render(request, "core/accepter_invitation.html",
                      {"form": AcceptationForm(), "organisation": invitation.organisation})
    form = AcceptationForm(request.POST)
    if form.is_valid():
        try:
            user, accepted = invitations.accepter(
                jeton, prenom=form.cleaned_data["prenom"], mot_de_passe=form.cleaned_data["mot_de_passe"])
        except invitations.InvitationInvalideError:
            return _invitation_invalide(request)
        except invitations.AdresseDejaUtiliseeError:
            form.add_error(None, "Un compte existe déjà pour cette adresse. Contactez le gérant de l'agence.")
        except ValidationError as erreur:
            form.add_error("mot_de_passe", erreur)
        else:
            record(Action.INVITATION_ACCEPTEE, request=request, user=user, objet_type="invitation",
                   objet_id=accepted.pk, details={"role": accepted.role})
            messages.success(request, "Votre accès est créé. Connectez-vous avec votre adresse e-mail.")
            return redirect("accounts_login")
    return render(request, "core/accepter_invitation.html",
                  {"form": form, "organisation": invitation.organisation})


def document_juridique(request, type):
    """Page publique d'un document juridique (voir core/juridique.py : version en vigueur, ou brouillon pour qui peut le lire, ou « pas encore publié »)."""
    from core.juridique import PAGE_PAR_TYPE, document_a_afficher
    from core.texte_juridique import vers_blocs
    page = PAGE_PAR_TYPE.get(type)
    if page is None:
        raise Http404
    document = document_a_afficher(type, request)
    return render(request, "core/document_juridique.html", {
        "document": document, "libelle": page.libelle, "blocs": vers_blocs(document.contenu) if document else [],
        "est_brouillon": document is not None and not document.est_publie})



@sans_panne
@gerant_requis
@require_http_methods(["GET", "POST"])
def equipe_roles(request):
    """Rôles d'agence : liste et création (IAM-2). Les refus du service sont dits en message, rien n'est contourné."""
    organisation = organisation_de(request.user)
    if request.method == "POST":
        try:
            roles_agence.creer(request.user, request.POST.get("nom", ""), request.POST.getlist("permissions"))
        except roles_agence.RoleRefuse as refus:
            messages.error(request, str(refus))
        else:
            messages.success(request, "Rôle créé.")
        return redirect("equipe_roles")
    return render(request, "core/equipe_roles.html", {
        "nav_actif": "equipe", "roles": RoleDefini.objects.filter(organisation=organisation).prefetch_related("permissions", "membres_porteurs"),
        "delegables": Permission.objects.filter(code__in=roles_agence.PERMISSIONS_DELEGABLES).order_by("code")})


@sans_panne
@gerant_requis
@require_POST
def equipe_supprimer_role(request, pk):
    role = get_object_or_404(RoleDefini, pk=pk, organisation=organisation_de(request.user), systeme=False)
    try:
        roles_agence.supprimer(request.user, role)
    except roles_agence.RoleRefuse as refus:
        messages.error(request, str(refus))
    else:
        messages.success(request, "Rôle supprimé : ses membres repassent en lecture seule.")
    return redirect("equipe_roles")


@sans_panne
@gerant_requis
@require_POST
def equipe_attribuer_role(request, pk):
    membre = _membre_de_mon_agence(request, pk)
    choisi = request.POST.get("role_agence", "")
    role = None
    if choisi:
        role = get_object_or_404(RoleDefini, pk=choisi if choisi.isdigit() else 0, organisation=organisation_de(request.user), systeme=False)
    try:
        roles_agence.attribuer(request.user, membre, role)
    except roles_agence.RoleRefuse as refus:
        messages.error(request, str(refus))
    else:
        record(Action.ROLE_MODIFIE, request=request, objet_type="membre", objet_id=membre.pk,
               details={"nouveau_role": role.code if role else Role.LECTURE_SEULE.value, "role_agence": bool(role)})
        messages.success(request, "Rôle attribué.")
    return redirect("equipe_membres")
