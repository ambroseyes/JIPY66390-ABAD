"""Urlconf de test : même projet, mais le préfixe de md_locative change (le lien du portail ne doit pas rester figé)."""
from django.urls import include, path

from src import urls as projet

_PREFIXE_ORIGINE = "XXL-IMMO/md_locative/"
urlpatterns = [p for p in projet.urlpatterns if str(p.pattern) != _PREFIXE_ORIGINE] + [
    path("AUTRE-PREFIXE/md_locative/", include("md_locative.urls")),
]
