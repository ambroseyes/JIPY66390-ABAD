from unicodedata import name
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.views.decorators.csrf import csrf_exempt
from django.views.generic.base import TemplateResponseMixin, View
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib import messages
from django.core.mail import send_mail
from py_essentials import simpleRandom as sr


from md_extranet.forms import ExtranetForm

from md_extranet.models import FICHE_EXTRANET
from md_locative.models import FICHE_PROPRIETAIRE_locat


@csrf_exempt
@login_required(login_url="accounts_login")
def index_EXTRANET(request):
    return render(request, "md_extranet/index.html")


#========================================================================================
#=======================CRUD GED============================================
#========================================================================================
class ListExtranet(TemplateResponseMixin, LoginRequiredMixin, View):
    context = dict()
    template_name = "md_extranet/pages/extranet/list_extranet.html"

    def get(self, request, *args, **kwoargs):
        extranets = FICHE_EXTRANET.objects.all()
        self.context['extranets'] = extranets
        return render(request, self.template_name, self.context)



class CreateExtranet(TemplateResponseMixin, LoginRequiredMixin, View):
    form = ExtranetForm
    context = dict()
    template_name = "md_extranet/pages/extranet/formulaire/add_extranet.html"


    def get(self, request, *args, **kwoargs):
        self.context['form'] = self.form()
        return render(request, self.template_name, self.context)


    def post(self, request, *args, **kwoargs):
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
    context = dict()
    template_name = "md_extranet/pages/extranet/formulaire/update_extranet.html"
    extranet = None

    def get_model(self, request, extra_id):
        try:
            self.extranet = FICHE_EXTRANET.objects.get(
                id=extra_id,
                user=request.user
            )
            return self.extranet
        except:
            pass


    def get(self, request, extra_id, *args, **kwoargs):
        self.extranet = self.get_model(request, extra_id)

        self.context['form'] = self.form(instance=self.extranet)
        self.context['extranet'] = self.extranet
        return render(request, self.template_name, self.context)
    

    def post(self, request, extra_id, *args, **kwoargs):
        self.extranet = self.get_model(request, extra_id)
        form = self.form(
            instance=self.extranet, 
            data=request.POST
        )

        if form.is_valid():
            form.save()
            messages.success(request, "Extranet modifier avec success")
            return redirect("list_extranet")

        self.context['form'] = form
        return render(request, self.template_name, self.context)


class DeleteExtranet(TemplateResponseMixin, LoginRequiredMixin, View):

    extranet = None

    def get_model(self, request, extra_id):
        try:
            self.extranet = FICHE_EXTRANET.objects.get(
                id=extra_id,
                user=request.user
            )
            return self.extranet
        except:
            pass


    def get(self, request, extra_id, *args, **kwoargs):
        self.extranet = self.get_model(request, extra_id)
        if self.extranet.image_logo:
            self.extranet.image_logo.close()
            self.extranet.image_logo.delete()
        self.extranet.delete()
        messages.error(request, "Extranet supprimer avec success")
        return redirect("list_extranet")





class InscriptionExtranet(TemplateResponseMixin, LoginRequiredMixin, View):
    context = dict()
    template_name = "md_extranet/pages/extranet/inscript_extranet.html"
    extranet = None
    user = None


    def get_model(self, request, user_id):
        try:
            self.user = FICHE_PROPRIETAIRE_locat.objects.get(
                id=user_id
            )
            return self.user
        except:
            pass

    def get(self, request, *args, **kwoargs):
        #self.extranet = FICHE_EXTRANET.objects.first()
        proprios = FICHE_PROPRIETAIRE_locat.objects.all()
        self.context['proprios'] = proprios
        return render(request, self.template_name, self.context)
    

    def post(self, request, user_id, *args, **kwoargs):
        self.extranet = FICHE_EXTRANET.objects.first()
        user = self.get_model(request, user_id)
        user.extranet_infos.login = user.email
        user.extranet_infos.password = sr.randomString(10)

        extranet_url = request.build_absolute_uri()
        title = f"Informations de connexion à votre extranet"
        message = f"Login : {user.extranet_infos.login} \n\n"\
                  f"Password : {user.extranet_infos.password}\n\n"\
                  f"Url : {extranet_url}\n\n"
        send_mail(title, message, 'lndronana@gmail.com', [user.email])
        user.extranet_infos.iscription = True
        user.extranet_infos.save()

        messages.success(request, "Inscription réussis avec success")
        return redirect("inscription_extranet")


class DesinscriptionExtranet(TemplateResponseMixin, LoginRequiredMixin, View):
    context = dict()
    template_name = "md_extranet/pages/extranet/inscript_extranet.html"
    user = None

    def get_model(self, request, user_id):
        try:
            self.user = FICHE_PROPRIETAIRE_locat.objects.get(
                id=user_id
            )
            return self.user
        except:
            pass
    

    def post(self, request, user_id, *args, **kwoargs):
        user = self.get_model(request, user_id)
        user.extranet_infos.login = None
        user.extranet_infos.password = None
        user.extranet_infos.iscription = False
        user.extranet_infos.save()

        title = f"Informations de Désinscription à votre extranet"
        message = f"L'administrateur vous a désincrit à l'extranet"
        send_mail(title, message, 'lndronana@gmail.com', [user.email])

        messages.error(request, "Désinscription réussis avec success")
        return redirect("inscription_extranet")




