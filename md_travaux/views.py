from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.views.generic.base import TemplateResponseMixin, View
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib import messages
from md_travaux.forms import DossierTravauxForm

from md_travaux.models import FICHE_DOSSIER_TRAVAUX
from accounts.utility.request_context import request_context
from accounts.utility.confirm_delete import ConfirmDeleteMixin
from core.scope import utilisateurs_du_perimetre
from django.http import Http404
from core.pagination import paginer
from core.listes import ConfigurationListe, appliquer, lire_etat

NAV_TRAVAUX = "travaux"
LISTE_TRAVAUX = ConfigurationListe(
    colonnes={"reference": "reference_travaux", "designation": "designation", "debut": "date_deb", "fin": "date_fin", "statut": "statut"},
    recherche=("reference_travaux", "designation"))



@login_required(login_url="accounts_login")
def index_travaux(request):
    return render(request, "md_travaux/index.html", {"nav_actif": NAV_TRAVAUX})


#========================================================================================
#=======================CRUD DOSSSIER TRAVAUX============================================
#========================================================================================
class ListDossierTravaux(TemplateResponseMixin, LoginRequiredMixin, View):
    context = request_context
    template_name = "md_travaux/pages/travaux/list_travaux.html"

    def get(self, request, *args, **kwoargs):
        self.context['nav_actif'] = NAV_TRAVAUX
        etat = lire_etat(request, LISTE_TRAVAUX)
        self.context['etat_liste'] = etat
        self.context['travaux'] = paginer(request, appliquer(
            FICHE_DOSSIER_TRAVAUX.objects.filter(user__in=utilisateurs_du_perimetre(request.user)), LISTE_TRAVAUX, etat))
        return render(request, self.template_name, self.context)



class CreateDossierTravaux(TemplateResponseMixin, LoginRequiredMixin, View):
    form = DossierTravauxForm
    context = request_context
    template_name = "md_travaux/pages/travaux/formulaires/form-travaux/add-travaux.html"


    def get(self, request, *args, **kwargs):
        self.context['nav_actif'] = NAV_TRAVAUX
        self.context['form'] = self.form(user=request.user)
        return render(request, self.template_name, self.context)


    def post(self, request, *args, **kwargs):
        form = self.form(request.POST, user=request.user)

        if form.is_valid():
            dossier_travo = form.save(commit=False)
            dossier_travo.user = request.user
            dossier_travo.save()

            messages.success(request, "Dossier travaux crée avec success")
            return redirect("liste_dossier_travaux")

        self.context['nav_actif'] = NAV_TRAVAUX
        self.context['form'] = form
        return render(request, self.template_name, self.context)


class UpdateDossierTravaux(TemplateResponseMixin, LoginRequiredMixin, View):
    form = DossierTravauxForm
    context = request_context
    template_name = "md_travaux/pages/travaux/formulaires/form-travaux/update-travaux.html"
    d_travo = None

    def get_model(self, request, id):
        try:
            self.d_travo = FICHE_DOSSIER_TRAVAUX.objects.get(
                id=id,
                user__in=utilisateurs_du_perimetre(request.user)
            )
            return self.d_travo
        except FICHE_DOSSIER_TRAVAUX.DoesNotExist:
            raise Http404 from None


    def get(self, request, id, *args, **kwargs):
        self.d_travo = self.get_model(request, id)

        self.context['nav_actif'] = NAV_TRAVAUX
        self.context['form'] = self.form(instance=self.d_travo, user=request.user)
        return render(request, self.template_name, self.context)
    

    def post(self, request, id, *args, **kwargs):
        self.d_travo = self.get_model(request, id)
        form = self.form(instance=self.d_travo, data=request.POST, user=request.user)

        if form.is_valid():
            form.save()
            messages.success(request, "Dossier travaux modifier avec success")
            return redirect("liste_dossier_travaux")

        self.context['nav_actif'] = NAV_TRAVAUX
        self.context['form'] = form
        return render(request, self.template_name, self.context)


class DeleteDossierTravaux(ConfirmDeleteMixin, TemplateResponseMixin, LoginRequiredMixin, View):
    # GET : confirmation sans écriture ; POST : suppression (ConfirmDeleteMixin).
    libelle = 'ce dossier de travaux'
    retour = 'liste_dossier_travaux'
    libelle_retour = 'Dossiers de travaux'
    nav_actif = 'travaux'
    annonce_cascade = True

    d_travo = None

    def get_model(self, request, id):
        try:
            self.d_travo = FICHE_DOSSIER_TRAVAUX.objects.get(
                id=id,
                user__in=utilisateurs_du_perimetre(request.user)
            )
            return self.d_travo
        except FICHE_DOSSIER_TRAVAUX.DoesNotExist:
            raise Http404 from None


    def post(self, request, id, *args, **kwargs):
        self.d_travo = self.get_model(request, id)
        self.d_travo.delete()
        messages.error(request, "Dossier travaux supprimer avec success")
        return redirect("liste_dossier_travaux")    



#========================================================================================
#=======================CRUD DEMANDE DEVS================================================
#========================================================================================
class ListDemandeDevis(TemplateResponseMixin, LoginRequiredMixin, View):
    context = request_context
    template_name = "md_travaux/pages/travaux/list_travaux.html"

    def get(self, request, *args, **kwoargs):
        self.context['nav_actif'] = NAV_TRAVAUX
        etat = lire_etat(request, LISTE_TRAVAUX)
        self.context['etat_liste'] = etat
        self.context['travaux'] = paginer(request, appliquer(
            FICHE_DOSSIER_TRAVAUX.objects.filter(user__in=utilisateurs_du_perimetre(request.user)), LISTE_TRAVAUX, etat))
        return render(request, self.template_name, self.context)



class CreateDemandeDevis(TemplateResponseMixin, LoginRequiredMixin, View):
    form = DossierTravauxForm
    context = request_context
    template_name = "md_travaux/pages/travaux/formulaires/form-travaux/add-travaux.html"


    def get(self, request, *args, **kwargs):
        self.context['nav_actif'] = NAV_TRAVAUX
        self.context['form'] = self.form(user=request.user)
        return render(request, self.template_name, self.context)


    def post(self, request, *args, **kwargs):
        form = self.form(request.POST, user=request.user)

        if form.is_valid():
            dossier_travo = form.save(commit=False)
            dossier_travo.user = request.user
            dossier_travo.save()

            messages.success(request, "Dossier travaux crée avec success")
            return redirect("liste_dossier_travaux")

        self.context['nav_actif'] = NAV_TRAVAUX
        self.context['form'] = form
        return render(request, self.template_name, self.context)


class UpdateDemandeDevis(TemplateResponseMixin, LoginRequiredMixin, View):
    form = DossierTravauxForm
    context = request_context
    template_name = "md_travaux/pages/travaux/formulaires/form-travaux/update-travaux.html"
    d_travo = None

    def get_model(self, request, id):
        try:
            self.d_travo = FICHE_DOSSIER_TRAVAUX.objects.get(
                id=id,
                user__in=utilisateurs_du_perimetre(request.user)
            )
            return self.d_travo
        except FICHE_DOSSIER_TRAVAUX.DoesNotExist:
            raise Http404 from None


    def get(self, request, id, *args, **kwargs):
        self.d_travo = self.get_model(request, id)

        self.context['nav_actif'] = NAV_TRAVAUX
        self.context['form'] = self.form(instance=self.d_travo, user=request.user)
        return render(request, self.template_name, self.context)
    

    def post(self, request, id, *args, **kwargs):
        self.d_travo = self.get_model(request, id)
        form = self.form(instance=self.d_travo, data=request.POST, user=request.user)

        if form.is_valid():
            form.save()
            messages.success(request, "Dossier travaux modifier avec success")
            return redirect("liste_dossier_travaux")

        self.context['nav_actif'] = NAV_TRAVAUX
        self.context['form'] = form
        return render(request, self.template_name, self.context)



class DeleteDemandeDevis(ConfirmDeleteMixin, TemplateResponseMixin, LoginRequiredMixin, View):
    # GET : confirmation sans écriture ; POST : suppression (ConfirmDeleteMixin).
    libelle = 'ce dossier de travaux'
    retour = 'liste_dossier_travaux'
    libelle_retour = 'Dossiers de travaux'
    nav_actif = 'travaux'

    d_travo = None

    def get_model(self, request, id):
        try:
            self.d_travo = FICHE_DOSSIER_TRAVAUX.objects.get(
                id=id,
                user__in=utilisateurs_du_perimetre(request.user)
            )
            return self.d_travo
        except FICHE_DOSSIER_TRAVAUX.DoesNotExist:
            raise Http404 from None


    def post(self, request, id, *args, **kwargs):
        self.d_travo = self.get_model(request, id)
        self.d_travo.delete()
        messages.error(request, "Dossier travaux supprimer avec success")
        return redirect("liste_dossier_travaux")    
