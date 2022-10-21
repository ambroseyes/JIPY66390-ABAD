from django.shortcuts import redirect, render
from django.shortcuts import render
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.views.decorators.csrf import csrf_exempt


from accounts.forms import LoginForm, UserEntrepriseForm



@csrf_exempt
def accounts_login(request):
    if request.method == 'POST':
        form = LoginForm(request.POST)
        if form.is_valid():
            cd = form.cleaned_data
            user = authenticate(request, username=cd['email'], password=cd['password'])
            if user is not None:
                login(request, user)
                messages.success(request, "Vous connecté, veuillez patienté....")
                return redirect('add_proj_mandat_reg')
            else:
                messages.error(request, "Données incorrectes")
                redirect('accounts_login')
    else:
        form = LoginForm()

    return render(request, 'accounts/login.html', {'form': form})


@csrf_exempt
def accounts_register(request):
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
    return render(request, 'accounts/register.html', {
        'form': form
    })


@login_required(login_url="accounts_login")
def accounts_logout(request):
    logout(request)
    return redirect('accounts_login')




