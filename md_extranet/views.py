from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.views.generic.base import TemplateResponseMixin, View
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib import messages
#from django.core.mail import send_mail
from templated_mail.mail import BaseEmailMessage
from django.utils.crypto import get_random_string


from md_extranet.forms import ExtranetForm

from md_extranet.models import FICHE_EXTRANET
from md_extranet.utily.functions import send_email_extranet
from md_locative.models import FICHE_PROPRIETAIRE_locat
from accounts.utility.request_context import request_context
from accounts.utility.confirm_delete import ConfirmDeleteMixin
from django.http import Http404


@login_required(login_url="accounts_login")
def index_EXTRANET(request):
    return render(request, "md_extranet/index.html")


#========================================================================================
#=======================CRUD GED============================================
#========================================================================================
class ListExtranet(TemplateResponseMixin, LoginRequiredMixin, View):
    context = request_context
    template_name = "md_extranet/pages/extranet/list_extranet.html"

    def get(self, request, *args, **kwargs):
        extranets = FICHE_EXTRANET.objects.filter(user=request.user)
        self.context['extranets'] = extranets
        return render(request, self.template_name, self.context)



class CreateExtranet(TemplateResponseMixin, LoginRequiredMixin, View):
    form = ExtranetForm
    context = request_context
    template_name = "md_extranet/pages/extranet/formulaire/add_extranet.html"


    def get(self, request, *args, **kwargs):
        self.context['form'] = self.form()
        return render(request, self.template_name, self.context)


    def post(self, request, *args, **kwargs):
        form = self.form(request.POST, request.FILES)

        if form.is_valid():
            extranet = form.save(commit=False)
            extranet.user = request.user
            extranet.save()

            messages.success(request, "Extranet crée avec success")
            return redirect("list_extranet")

        self.context['form'] = form
        return render(request, self.template_name, self.context)


class UpdateExtranet(TemplateResponseMixin, LoginRequiredMixin, View):
    form = ExtranetForm
    context = request_context
    template_name = "md_extranet/pages/extranet/formulaire/update_extranet.html"
    extranet = None

    def get_model(self, request, extra_id):
        try:
            self.extranet = FICHE_EXTRANET.objects.get(
                id=extra_id,
                user=request.user
            )
            return self.extranet
        except FICHE_EXTRANET.DoesNotExist:
            raise Http404


    def get(self, request, extra_id, *args, **kwargs):
        self.extranet = self.get_model(request, extra_id)

        self.context['form'] = self.form(instance=self.extranet)
        self.context['extranet'] = self.extranet
        return render(request, self.template_name, self.context)
    

    def post(self, request, extra_id, *args, **kwargs):
        self.extranet = self.get_model(request, extra_id)
        form = self.form(
            instance=self.extranet, 
            data=request.POST
        )

        if form.is_valid():
            form.save()
            messages.success(request, "Extranet modifier avec success")
            return redirect("list_extranet")

        self.context['extranet'] = self.extranet

        self.context['form'] = form
        return render(request, self.template_name, self.context)


class DeleteExtranet(ConfirmDeleteMixin, TemplateResponseMixin, LoginRequiredMixin, View):
    # GET : confirmation sans écriture ; POST : suppression (ConfirmDeleteMixin).
    libelle = 'cet extranet'
    retour = 'list_extranet'
    libelle_retour = 'Extranets'
    nav_actif = 'proprietaires'

    extranet = None

    def get_model(self, request, extra_id):
        try:
            self.extranet = FICHE_EXTRANET.objects.get(
                id=extra_id,
                user=request.user
            )
            return self.extranet
        except FICHE_EXTRANET.DoesNotExist:
            raise Http404


    def post(self, request, extra_id, *args, **kwargs):
        self.extranet = self.get_model(request, extra_id)
        if self.extranet.image_logo:
            self.extranet.image_logo.close()
            self.extranet.image_logo.delete()
        self.extranet.delete()
        messages.error(request, "Extranet supprimer avec success")
        return redirect("list_extranet")





class InscriptionExtranet(TemplateResponseMixin, LoginRequiredMixin, View):
    context = request_context
    template_name = "md_extranet/pages/extranet/inscript_extranet.html"
    extranet = None
    user = None


    def get_model(self, request, user_id):
        try:
            # Le propriétaire doit appartenir au compte connecté : jamais d'accès par le seul identifiant.
            self.user = FICHE_PROPRIETAIRE_locat.objects.get(
                id=user_id, user=request.user
            )
            return self.user
        except FICHE_PROPRIETAIRE_locat.DoesNotExist:
            raise Http404

    def get(self, request, *args, **kwargs):
        #self.extranet = FICHE_EXTRANET.objects.first()
        proprios = FICHE_PROPRIETAIRE_locat.objects.filter(extranet_infos__extranet__user=request.user)
        self.context['proprios'] = proprios
        return render(request, self.template_name, self.context)
    

    def post(self, request, user_id, *args, **kwargs):
        user = self.get_model(request, user_id)
        if user.extranet_infos:
            user.extranet_infos.iscription = True
            send_email_extranet(
                request, 
                user
            )
        else:
            self.extranet = FICHE_EXTRANET.objects.first()
            user.extranet_infos.username = user.email
            user.extranet_infos.password = get_random_string(10)

            #================send email
            send_email_extranet(
                request, 
                user
            )
            user.extranet_infos.iscription = True
            user.extranet_infos.email_envoye = True
        
        user.extranet_infos.save()

        messages.success(request, "Inscription réussis avec success")
        return redirect("inscription_extranet")



class DesinscriptionExtranet(TemplateResponseMixin, LoginRequiredMixin, View):
    context = request_context
    template_name = "md_extranet/pages/extranet/inscript_extranet.html"
    user = None

    def get_model(self, request, user_id):
        try:
            # Le propriétaire doit appartenir au compte connecté : jamais d'accès par le seul identifiant.
            self.user = FICHE_PROPRIETAIRE_locat.objects.get(
                id=user_id, user=request.user
            )
            return self.user
        except FICHE_PROPRIETAIRE_locat.DoesNotExist:
            raise Http404
    
    
    def post(self, request, user_id, *args, **kwargs):
        user = self.get_model(request, user_id)
        user.extranet_infos.iscription = False
        user.extranet_infos.save()

        BaseEmailMessage(
            template_name='email/desinscrip_extra.html').send(to=[user.email]
        )

        messages.error(request, "Désinscription réussis avec success")
        return redirect("inscription_extranet")




