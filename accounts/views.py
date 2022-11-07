from django.shortcuts import redirect, render
from django.shortcuts import render
from django.contrib.auth import login, logout, authenticate
from accounts.authentication import EmailAuthBackend
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.views.decorators.csrf import csrf_exempt
from django.views.generic.base import TemplateResponseMixin, View

from accounts.forms import (
    LoginForm, 
    UserEntrepriseForm, 
    UserEtablissementForm, 
    UserParticularForm, 
    UserForm
)
from accounts.models import UserImmoNoPro


@csrf_exempt
def landing_page(request):
    return render(request, "accounts/index_creation_compt.html")


@csrf_exempt
def accounts_register_index(request):
    return render(request, "accounts/index_creation_compt.html")


@csrf_exempt
def accounts_login(request):
    if request.method == 'POST':
        form = LoginForm(request.POST)
        if form.is_valid():
            cd = form.cleaned_data

            #call custom authenticate function
            user = authenticate(
                request,
                username=cd['email'], 
                password=cd['password']
            )
            if user is not None:
                login(request, user)
                messages.success(request, "Bien venu")
                return redirect('index_reg')
            else:
                messages.error(request, "Données incorrectes")
                redirect('accounts_login')
    else:
        form = LoginForm()

    return render(request, 'accounts/login.html', {'form': form})




class AccountsRegisterParticulier(TemplateResponseMixin, View):
    form = UserParticularForm
    form_user = UserForm
    context = dict()
    template_name = "accounts/register-particulier.html"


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

            particulier = form.save(commit=False)
            particulier.user = new_user
            particulier.save()

            messages.success(
                request, 
                "Votre compte a été crée avec succès<br> <b>Merci de vous connecter</b>"
            )
            return redirect('accounts_login')

        self.context['form'] = form
        return render(request, self.template_name, self.context)



class AccountsRegisterEntrep(TemplateResponseMixin, View):
    form = UserEntrepriseForm
    form_user = UserForm
    context = dict()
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

            messages.success(
                request, 
                "Votre compte a été crée avec succès<br> <b>Merci de vous connecter</b>"
            )
            return redirect('accounts_login')

        self.context['form'] = form
        return render(request, self.template_name, self.context)


class AccountsRegisterPro(TemplateResponseMixin, View):
    form = UserEtablissementForm
    form_user = UserForm
    context = dict()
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

            messages.success(
                request, 
                "Votre compte a été crée avec succès<br> <b>Merci de vous connecter</b>"
            )
            return redirect('accounts_login')

        self.context['form'] = form
        return render(request, self.template_name, self.context)



@login_required(login_url="accounts_login")
def accounts_logout(request):
    logout(request)
    return redirect('accounts_login')




