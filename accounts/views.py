from django.shortcuts import redirect, render
from django.shortcuts import render
from django.contrib.auth import login, logout
from accounts.authentication import EmailAuthBackend
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.views.decorators.csrf import csrf_exempt


from accounts.forms import LoginForm, UserEntrepriseForm, UserEtablissementForm, UserParticularForm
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
            user = EmailAuthBackend.authenticate(
                request, 
                UserImmoNoPro, 
                username=cd['email'], 
                password=cd['password']
            )
            if user is not None:
                dir(user)
                if user.actived:
                    login(request, user)
                    messages.success(request, "Bien venu")
                    return redirect('add_proj_mandat_reg')
                else:
                    return redirect('landing_page')
                
                
            else:
                messages.error(request, "Données incorrectes")
                redirect('accounts_login')
    else:
        form = LoginForm()

    return render(request, 'accounts/login.html', {'form': form})





@csrf_exempt
def accounts_register_particulier(request):
    if request.method=="POST":
        form = UserParticularForm(request.POST)
        if form.is_valid():
            new_user = form.save(commit=False)
            new_user.username = form.cleaned_data['email']
            new_user.set_password(form.cleaned_data['password'])
            new_user.save()
            messages.success(
                request, 
                "Votre compte a été crée avec succès <br> <b>Merci de vous connecter</b>"
            )
            return redirect('accounts_login')
    else:
        form = UserParticularForm()
    return render(request, 'accounts/register-particulier.html', {
        'form': form
    })


@csrf_exempt
def accounts_register_entrep(request):
    if request.method=="POST":
        form = UserEntrepriseForm(request.POST)
        if form.is_valid():
            new_user = form.save(commit=False)
            new_user.username = form.cleaned_data['email']
            new_user.set_password(form.cleaned_data['password'])
            new_user.save()
            messages.success(request, 
                        "Votre compte a été crée avec succès <br> <b>Merci de vous connecter</b>")
            return redirect('accounts_login')
    else:
        form = UserEntrepriseForm()
    return render(request, 'accounts/register-entrep.html', {
        'form': form
    })


@csrf_exempt
def accounts_register_pro(request):
    if request.method=="POST":
        form = UserEtablissementForm(request.POST)
        if form.is_valid():
            new_user = form.save(commit=False)
            new_user.username = form.cleaned_data['email']
            new_user.set_password(form.cleaned_data['password'])
            new_user.save()
            messages.success(request, 
                        "Votre compte a été crée avec succès <br> <b>Merci de vous connecter</b>")
            return redirect('accounts_login')
    else:
        form = UserEtablissementForm()
    return render(request, 'accounts/register-pro.html', {
        'form': form
    })


@login_required(login_url="accounts_login")
def accounts_logout(request):
    logout(request)
    return redirect('accounts_login')




