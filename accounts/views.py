from django.shortcuts import redirect, render
from django.shortcuts import render
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.views.generic.base import TemplateResponseMixin, View
from accounts.utility.function import send_email_login


from accounts.forms import (
    LoginForm, 
    UserEntrepriseForm, 
    UserEtablissementForm, 
    UserParticularForm, 
    UserForm
)
from accounts.utility.request_context import request_context
from accounts.utility import login_throttle
from audit.models import Action, Resultat
from audit.services import record




def accounts_register_index(request):
    return render(request, "accounts/index_creation_compt.html")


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
                record(Action.CONNEXION, request=request, user=user)
                return redirect('index_annones')
            else:
                login_throttle.record_failure(request, cd['email'])
                # Ni l'identifiant saisi ni le mot de passe ne sont conservés : acteur inconnu, adresse seulement.
                record(Action.CONNEXION, request=request, resultat=Resultat.ECHEC)
                messages.error(request, "Données incorrectes")
                redirect('accounts_login')
    else:
        form = LoginForm()

    return render(request, 'accounts/login.html', {'form': form})


class AccountsRegisterParticulier(TemplateResponseMixin, View):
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
        
        if form_user.is_valid() and form.is_valid():
            new_user = form_user.save(commit=False)
            new_user.username = form.cleaned_data['email']
            new_user.set_password(form.cleaned_data['password'])
            new_user.save()

            particulier = form.save(commit=False)
            particulier.user = new_user
            particulier.save()
            send_email_login(request, new_user)
            messages.success(
                request, 
                "Votre compte <b>PARTICULIER</b>  a été crée avec succès<br> <b>un EMAIL avec le lien de connexion vous a été envoyer</b>"
            )
            return redirect('accounts_register_particulier')

        self.context['form'] = form
        return render(request, self.template_name, self.context)



class AccountsRegisterEntrep(TemplateResponseMixin, View):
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

        if form_user.is_valid() and form.is_valid():
            new_user = form_user.save(commit=False)
            new_user.username = form.cleaned_data['email']
            new_user.set_password(form.cleaned_data['password'])
            new_user.save()

            entrep = form.save(commit=False)
            entrep.user = new_user
            entrep.save()

            send_email_login(request, new_user)
            messages.success(
                request, 
                "Votre compte <b>ENTREPRISE</b> a été crée avec succès<br> <b>un EMAIL avec le lien de connexion vous a été envoyer</b>"
            )

            return redirect('accounts_register_entrep')

        self.context['form'] = form
        return render(request, self.template_name, self.context)


class AccountsRegisterPro(TemplateResponseMixin, View):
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

        if form_user.is_valid() and form.is_valid():
            new_user = form_user.save(commit=False)
            new_user.username = form.cleaned_data['email']
            new_user.set_password(form.cleaned_data['password'])
            new_user.save()

            pro = form.save(commit=False)
            pro.user = new_user
            pro.save()

            send_email_login(request, new_user)
            messages.success(
                request, 
                "Votre compte <b>PRO</b> a été crée avec succès<br> <b>Merci de vous connecter</b>"
            )
            return redirect('accounts_register_pro')

        self.context['form'] = form
        return render(request, self.template_name, self.context)



@login_required(login_url="accounts_login")
def accounts_logout(request):
    if request.user.is_authenticated:
        record(Action.DECONNEXION, request=request)
    logout(request)
    return redirect('accounts_login')


@login_required(login_url="accounts_login")
def accounts_mon_compte(request):
    return render(request, "accounts/mon_compte.html", {"nav_actif": "compte"})


@login_required(login_url="accounts_login")
def aide(request):
    return render(request, "accounts/aide.html", {"nav_actif": "aide"})
