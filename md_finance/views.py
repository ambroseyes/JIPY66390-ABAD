from django.shortcuts import render
from django.shortcuts import redirect, get_object_or_404
from django.views.generic.base import TemplateResponseMixin, View
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.decorators import login_required
from django.contrib import messages

from md_finance.forms import CalculPretForm, PretImmoForm, EcheanceForm, UpdateForm
from md_finance.models import FICHE_ECHEANCE, FICHE_PRET_IMMOBILIER
from accounts.utility.request_context import request_context
from accounts.utility.confirm_delete import ConfirmDeleteMixin
from core.scope import utilisateurs_du_perimetre
from django.http import Http404


@login_required(login_url="accounts_login")
def index_md_finance(request):
    context = {}
    context['form'] = CalculPretForm()
    return render(request, 'md_finance/pages/index.html', context)

class CreatePretImmo(TemplateResponseMixin, LoginRequiredMixin, View):
    form_pret = PretImmoForm
    template_name = "md_finance/pages/formulaire/pret-imo/add_pret.html"
    context = request_context
    def get(self, request, *args, **kwargs):
        self.context['form_pret'] = self.form_pret(user=request.user)
        
        return render(request, self.template_name, self.context)


    def post(self, request, *args, **kwargs):
        form_pret = self.form_pret(request.POST, user=request.user)

        if form_pret.is_valid():
            pret = form_pret.save(commit=False)
            pret.user = request.user
            pret.save()

            messages.success(request, "Pret ajouter avec success")
            return redirect('ajouter_pret_md_finance')

        self.context['form_pret'] = form_pret
        return render(request, self.template_name, self.context)


class UpdatePretImmo(TemplateResponseMixin, LoginRequiredMixin, View):
    form_pret = PretImmoForm
    template_name = "md_finance/pages/formulaire/pret-imo/update_pret.html"
    context = request_context
    pret = None

    def get_model(self, request, pret_id):
        try:
            self.pret = FICHE_PRET_IMMOBILIER.objects.get(
                id=pret_id,
                user__in=utilisateurs_du_perimetre(request.user)
            )
            return self.pret
        except FICHE_PRET_IMMOBILIER.DoesNotExist:
            raise Http404


    def get(self, request, pret_id, *args, **kwargs):
        self.pret = self.get_model(request, pret_id)
        self.context['form_pret'] = self.form_pret(instance=self.pret, user=request.user)
        self.context['pret'] = self.pret
        
        return render(request, self.template_name, self.context)


    def post(self, request, pret_id, *args, **kwargs):
        self.pret = self.get_model(request, pret_id)
        form_pret = self.form_pret(instance=self.pret, data=request.POST, user=request.user)

        if form_pret.is_valid():
            form_pret.save()

            messages.success(request, "Pret modifier avec success")
            return redirect('update_pret_immo', self.pret.id)

        self.context['pret'] = self.pret

        self.context['form_pret'] = form_pret
        return render(request, self.template_name, self.context)


class DeletePretImmo(ConfirmDeleteMixin, TemplateResponseMixin, LoginRequiredMixin, View):
    # GET : confirmation sans écriture ; POST : suppression (ConfirmDeleteMixin).
    libelle = 'ce prêt'
    retour = 'index_md_finance'
    libelle_retour = 'Prêts'
    nav_actif = 'prets'

    pret = None

    def get_model(self, request, pret_id):
        try:
            self.pret = FICHE_PRET_IMMOBILIER.objects.get(
                id=pret_id,
                user__in=utilisateurs_du_perimetre(request.user)
            )
            return self.pret
        except FICHE_PRET_IMMOBILIER.DoesNotExist:
            raise Http404


    def post(self, request, pret_id, *args, **kwargs):
        self.pret = self.get_model(request, pret_id)
        self.pret.delete()
        messages.error(request, "Pret supprimer avec success")
        return redirect('index_md_finance')


#===================================================================================
#===========================CRUD ECHEANCE IMMO======================================
#===================================================================================

class CreateEcheancePretImmo(TemplateResponseMixin, LoginRequiredMixin, View):
    form_echeance = EcheanceForm
    template_name = "md_finance/pages/formulaire/echeance-immo/add_echeance.html"
    context = request_context
    pret=None

    def get_model(self, request, pret_id):
        try:
            self.pret = FICHE_PRET_IMMOBILIER.objects.get(
                id = pret_id,
                user__in=utilisateurs_du_perimetre(request.user),
            )
            return self.pret
        except FICHE_PRET_IMMOBILIER.DoesNotExist:
            raise Http404


    def get(self, request, pret_id, *args, **kwargs):
        self.pret = self.get_model(request, pret_id)
        self.context['form_echeance'] = self.form_echeance(pret=self.pret)
        self.context['pret'] = self.pret
        
        return render(request, self.template_name, self.context)


    def post(self, request, pret_id, *args, **kwargs):
        self.pret = self.get_model(request, pret_id)
        form_echeance = self.form_echeance(request.POST, pret=self.pret)

        if form_echeance.is_valid():
            echeance = form_echeance.save(commit=False)
            echeance.pret_immo = self.pret
            echeance.save()

            messages.success(request, f"Echeance ajouter avec success dans « {self.pret.designation} »")
            return redirect('ajouter_echeance', self.pret.id)

        self.context['pret'] = self.pret  # le gabarit construit l'action du formulaire avec le prêt
        self.context['form_echeance'] = form_echeance
        return render(request, self.template_name, self.context)



class UpdateEcheancePretImmo(TemplateResponseMixin, LoginRequiredMixin, View):
    form_echeance = UpdateForm
    template_name = "md_finance/pages/formulaire/echeance-immo/update_echeance.html"
    context = request_context
    echeance = None

    def get_model(self, request, echean_id):
        try:
            self.echeance = FICHE_ECHEANCE.objects.get(
                id=echean_id,
                pret_immo__user__in=utilisateurs_du_perimetre(request.user),
            )
            return self.echeance
        except FICHE_ECHEANCE.DoesNotExist:
            raise Http404


    def get(self, request, echean_id, *args, **kwargs):
        self.echeance = self.get_model(request, echean_id)

        self.context['form_echeance'] = self.form_echeance(instance=self.echeance, user=request.user)
        self.context['echeance'] = self.echeance
        
        return render(request, self.template_name, self.context)


    def post(self, request, echean_id, *args, **kwargs):
        self.echeance = self.get_model(request, echean_id)
        form_echeance = self.form_echeance(instance=self.echeance, data=request.POST, user=request.user)

        if form_echeance.is_valid():
            form_echeance.save()

            messages.success(request, "Echéance modifier avec success")
            return redirect('update_echeance_immo', self.echeance.pret_immo_id, self.echeance.id)

        self.context['echeance'] = self.echeance

        self.context['form_echeance'] = form_echeance
        return render(request, self.template_name, self.context)



class DeleteEcheancePretImmo(ConfirmDeleteMixin, TemplateResponseMixin, LoginRequiredMixin, View):
    # GET : confirmation sans écriture ; POST : suppression (ConfirmDeleteMixin).
    libelle = 'cette échéance'
    retour = 'index_md_finance'
    libelle_retour = 'Prêts'
    nav_actif = 'prets'

    echeance = None

    def get_model(self, request, echean_id):
        try:
            self.echeance = FICHE_ECHEANCE.objects.get(
                id=echean_id,
                pret_immo__user__in=utilisateurs_du_perimetre(request.user),
            )
            return self.echeance
        except FICHE_ECHEANCE.DoesNotExist:
            raise Http404


    def post(self, request, echean_id, *args, **kwargs):
        self.echeance = self.get_model(request, echean_id)
        self.echeance.delete()
        messages.error(request, "Écheance supprimer avec success")
        return redirect('index_md_finance')












