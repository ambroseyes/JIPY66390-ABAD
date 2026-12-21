"""Simulation de portefeuille (INV-18) : lecture seule, soumise en GET. Aucune écriture, ni comptable ni autre."""
from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.views.decorators.http import require_GET

from md_finance.forms_portefeuille import SimulationPortefeuilleForm


@login_required(login_url="accounts_login")
@require_GET
def simulation_portefeuille(request):
    soumis = any(nom in request.GET for nom in SimulationPortefeuilleForm.base_fields)
    form = SimulationPortefeuilleForm(request.GET if soumis else None)
    resultat = form.resultat if soumis and form.is_valid() else None
    return render(request, "md_finance/pages/simulation_portefeuille.html", {"form": form, "resultat": resultat, "nav_actif": "simulation_portefeuille"})
