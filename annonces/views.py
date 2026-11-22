from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from annonces.home import construire_accueil


@login_required(login_url="accounts_login")
def index_annones(request):
    """Accueil : ce qui mérite l'attention du compte connecté, calculé sur ses données réelles."""
    return render(request, "annonces/index.html", {
        "accueil": construire_accueil(request.user),
        "nav_actif": "accueil",
    })
