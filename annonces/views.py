from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.views.decorators.csrf import csrf_exempt


@csrf_exempt
@login_required(login_url="accounts_login")
def index_annones(request):
    return render(request, "annonces/index.html")