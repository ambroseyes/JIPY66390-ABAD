import logging
import smtplib

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.core.mail import BadHeaderError
from django.db import DataError, IntegrityError, transaction
from django.shortcuts import redirect, render
from django.utils.decorators import method_decorator
from django.urls import reverse
from django.views.decorators.http import require_POST
from django.views.generic.base import TemplateResponseMixin, View

from accounts.acceptation_cgu import (
    MESSAGE_CASE,
    CguRequise,
    lire_acceptation,
    reponse_inscription_fermee,
)
from accounts.forms import (
    LoginForm,
    UserEntrepriseForm,
    UserEtablissementForm,
    UserForm,
    UserParticularForm,
)
from accounts import retour_connexion
from accounts.utility import login_throttle
from accounts.utility.function import send_email_login
from accounts.utility.public_signup import (
    InscriptionPubliqueRequise,
    inscription_publique_requise,
)
from accounts.utility.request_context import request_context
from audit.models import Action, Resultat
from audit.services import record
from core.acceptations import AcceptationRefusee, enregistrer_acceptation
from core.agence_active import CLE_SESSION_AGENCE
from core.models import AcceptationJuridique, DocumentJuridique, Membre, TypeCompte
from identites.limitation import LIMITE_ENTREE, limiter
from identites.type_compte import appliquer as poser_type_compte
from profils.sections import sections_du_compte


@inscription_publique_requise
def accounts_register_index(request):
    if DocumentJuridique.en_vigueur("cgu") is None:           # pas de CGU publiée : on ne mène pas vers un formulaire fermé
        return reponse_inscription_fermee(request)
    return render(request, "accounts/index_creation_compt.html")


logger = logging.getLogger(__name__)

# Après l'inscription on arrive sur la page de connexion (pas sur un formulaire d'inscription vide) : l'étape suivante est de se connecter.
MESSAGE_COMPTE_CREE = "Votre compte {type} est créé. Connectez-vous avec votre adresse e-mail et votre mot de passe."
MESSAGE_IDENTIFIANTS_INCORRECTS = (
    "Données incorrectes : adresse e-mail ou mot de passe incorrect. Vérifiez votre saisie, ou utilisez « Mot de passe oublié ? » pour en choisir un nouveau."
)


def _valider(form_user, form) -> bool:
    """Valide les deux formulaires ; l'erreur d'adresse du formulaire d'identifiants (adresse indisponible) est montrée sur le champ « e-mail »
    de la page, qui n'affiche que le second formulaire : sans cela l'inscription échouait sans aucun message."""
    identifiants_valides = form_user.is_valid()
    valide = form.is_valid() and identifiants_valides
    for erreur in form_user.errors.get("email", []):
        if "email" in form.fields:
            form.add_error("email", erreur)
    return valide


def _creer_compte(request, form_user, form, acceptation, type_compte=''):
    """Crée l'utilisateur, son profil ET la preuve d'acceptation des CGU dans UNE transaction (jamais d'utilisateur sans profil ni sans preuve),
    puis envoie l'e-mail. `AcceptationRefusee` annule tout : ni compte ni preuve.

    L'e-mail part après la création : sa panne est journalisée et signalée, elle n'annule pas l'inscription.
    Renvoie (utilisateur, e-mail_envoyé).
    """
    with transaction.atomic():
        new_user = form_user.save(commit=False)
        new_user.username = form.cleaned_data['email']
        new_user.set_password(form.cleaned_data['password'])
        new_user.save()
        profil = form.save(commit=False)
        profil.user = new_user
        profil.save()
        enregistrer_acceptation(new_user, contexte=AcceptationJuridique.SIGNUP, **acceptation)
        poser_type_compte(new_user, type_compte)
    try:
        send_email_login(request, new_user)
    except (OSError, smtplib.SMTPException, BadHeaderError):
        logger.exception("e-mail de connexion non envoyé (utilisateur %s)", new_user.pk)
        return new_user, False
    return new_user, True


def accounts_login(request):
    if request.method == 'POST':
        form = LoginForm(request.POST)
        if form.is_valid():
            cd = form.cleaned_data
            if login_throttle.is_locked(request, cd['email']):
                record(Action.CONNEXION_BLOQUEE, request=request, resultat=Resultat.REFUS)
                messages.error(request, "Trop de tentatives. Réessayez dans quelques minutes.")
                return render(request, 'accounts/login.html', {'form': form}, status=429)
            user = authenticate(
                request,
                username=cd['email'], 
                password=cd['password']
            )
            
            if user is not None:
                login_throttle.reset(request, cd['email'])
                login(request, user)
                request.session.pop(CLE_SESSION_AGENCE, None)     # IAM-3 : un choix d'agence d'une session précédente n'est jamais repris
                record(Action.CONNEXION, request=request, user=user)
                if Membre.objects.filter(user=user).count() > 1:
                    return redirect('mes_agences')              # plusieurs agences : l'utilisateur choisit où travailler
                return redirect(retour_connexion.destination(request, reverse('index_annones')))
            else:
                login_throttle.record_failure(request, cd['email'])
                # Ni l'identifiant saisi ni le mot de passe ne sont conservés : acteur inconnu, adresse seulement.
                record(Action.CONNEXION, request=request, resultat=Resultat.ECHEC)
                messages.error(request, MESSAGE_IDENTIFIANTS_INCORRECTS)
    else:
        retour_connexion.memoriser(request)
        form = LoginForm()

    return render(request, 'accounts/login.html', {'form': form})


# Un plafond d'envois partagé par les trois inscriptions par e-mail ; l'affichage des pages (GET) ne compte pas.
limiter_inscription = method_decorator(limiter("inscription-email", LIMITE_ENTREE), name="post")


@limiter_inscription
class AccountsRegisterParticulier(InscriptionPubliqueRequise, CguRequise, TemplateResponseMixin, View):
    type_compte = TypeCompte.PERSONNEL.value
    form = UserParticularForm
    form_user = UserForm
    context = request_context
    template_name = "accounts/register-particulier.html"


    def get(self, request, *args, **kwargs):
        self.context['form'] = self.form()
        return render(request, self.template_name, self.context)

    def post(self, request, *args, **kwargs):
        form_user = self.form_user(request.POST)
        form = self.form(request.POST)
        
        formulaires_valides = _valider(form_user, form)
        acceptation, message = lire_acceptation(request.POST)
        if message == MESSAGE_CASE:
            form.add_error(None, message)
        elif message:                                   # version illisible : ce n'est pas celle d'un formulaire que nous avons présenté
            return self.conflit(request, form)
        if formulaires_valides and acceptation:
            try:
                new_user, mail_envoye = _creer_compte(request, form_user, form, acceptation, self.type_compte)
            except AcceptationRefusee:
                return self.conflit(request, form)
            except (IntegrityError, DataError):
                logger.exception("inscription refusée par la base")
                form.add_error(None, "Ce compte n'a pas pu être créé : cette adresse ou ces coordonnées sont peut-être déjà utilisées.")
                self.context['form'] = form
                return render(request, self.template_name, self.context)
            if not mail_envoye:
                messages.warning(request, "Votre compte est créé, mais l'e-mail de connexion n'a pas pu être envoyé : vous pouvez tout de même vous connecter.")
            messages.success(
                request, 
                MESSAGE_COMPTE_CREE.format(type="particulier")
            )
            return redirect('accounts_login')

        self.context['form'] = form
        return render(request, self.template_name, self.context)



@limiter_inscription
class AccountsRegisterEntrep(InscriptionPubliqueRequise, CguRequise, TemplateResponseMixin, View):
    type_compte = TypeCompte.ENTREPRISE.value
    form = UserEntrepriseForm
    form_user = UserForm
    context = request_context
    template_name = "accounts/register-entrep.html"


    def get(self, request, *args, **kwargs):
        self.context['form'] = self.form()
        self.context['form_user'] = self.form_user()
        return render(request, self.template_name, self.context)

    def post(self, request, *args, **kwargs):
        form_user = self.form_user(request.POST)
        form = self.form(request.POST)

        formulaires_valides = _valider(form_user, form)
        acceptation, message = lire_acceptation(request.POST)
        if message == MESSAGE_CASE:
            form.add_error(None, message)
        elif message:                                   # version illisible : ce n'est pas celle d'un formulaire que nous avons présenté
            return self.conflit(request, form)
        if formulaires_valides and acceptation:
            try:
                new_user, mail_envoye = _creer_compte(request, form_user, form, acceptation, self.type_compte)
            except AcceptationRefusee:
                return self.conflit(request, form)
            except (IntegrityError, DataError):
                logger.exception("inscription refusée par la base")
                form.add_error(None, "Ce compte n'a pas pu être créé : cette adresse ou ces coordonnées sont peut-être déjà utilisées.")
                self.context['form'] = form
                return render(request, self.template_name, self.context)
            if not mail_envoye:
                messages.warning(request, "Votre compte est créé, mais l'e-mail de connexion n'a pas pu être envoyé : vous pouvez tout de même vous connecter.")
            messages.success(
                request, 
                MESSAGE_COMPTE_CREE.format(type="entreprise")
            )
            return redirect('accounts_login')

        self.context['form'] = form
        return render(request, self.template_name, self.context)


@limiter_inscription
class AccountsRegisterPro(InscriptionPubliqueRequise, CguRequise, TemplateResponseMixin, View):
    type_compte = TypeCompte.PROFESSIONNEL.value
    form = UserEtablissementForm
    form_user = UserForm
    context = request_context
    template_name = "accounts/register-pro.html"


    def get(self, request, *args, **kwargs):
        self.context['form'] = self.form()
        self.context['form_user'] = self.form_user()
        return render(request, self.template_name, self.context)

    def post(self, request, *args, **kwargs):
        form_user = self.form_user(request.POST)
        form = self.form(request.POST)

        formulaires_valides = _valider(form_user, form)
        acceptation, message = lire_acceptation(request.POST)
        if message == MESSAGE_CASE:
            form.add_error(None, message)
        elif message:                                   # version illisible : ce n'est pas celle d'un formulaire que nous avons présenté
            return self.conflit(request, form)
        if formulaires_valides and acceptation:
            try:
                new_user, mail_envoye = _creer_compte(request, form_user, form, acceptation, self.type_compte)
            except AcceptationRefusee:
                return self.conflit(request, form)
            except (IntegrityError, DataError):
                logger.exception("inscription refusée par la base")
                form.add_error(None, "Ce compte n'a pas pu être créé : cette adresse ou ces coordonnées sont peut-être déjà utilisées.")
                self.context['form'] = form
                return render(request, self.template_name, self.context)
            if not mail_envoye:
                messages.warning(request, "Votre compte est créé, mais l'e-mail de connexion n'a pas pu être envoyé : vous pouvez tout de même vous connecter.")
            messages.success(
                request, 
                MESSAGE_COMPTE_CREE.format(type="professionnel")
            )
            return redirect('accounts_login')

        self.context['form'] = form
        return render(request, self.template_name, self.context)



@login_required(login_url="accounts_login")
@require_POST  # une déconnexion par simple lien (GET) pourrait être déclenchée depuis un autre site
def accounts_logout(request):
    if request.user.is_authenticated:
        record(Action.DECONNEXION, request=request)
    logout(request)
    return redirect('accounts_login')


@login_required(login_url="accounts_login")
def accounts_mon_compte(request):
    return render(request, "accounts/mon_compte.html", {"nav_actif": "compte", "sections": sections_du_compte(request.user)})


@login_required(login_url="accounts_login")
def aide(request):
    return render(request, "accounts/aide.html", {"nav_actif": "aide"})
