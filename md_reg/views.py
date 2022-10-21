from django.shortcuts import redirect, render
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse
from django.views.generic.base import TemplateResponseMixin, View
from django.contrib.auth.mixins import LoginRequiredMixin


from md_locative.models import FICHE_PROPRIETAIRE_locat
from md_reg.forms import AutreInfosForm, ProjetMandatForm, MandatForm
from md_reg.models import FICHE_PROJET_MANDAT
from md_reg.utility.functions import delete_mandat


@csrf_exempt
@login_required(login_url="accounts_login")
def index_mandat_reg(request):
    context = dict()
    projet_mandats = FICHE_PROJET_MANDAT.objects.filter(is_mandat=False, user=request.user)
    mandats = FICHE_PROJET_MANDAT.objects.filter(is_mandat=True, user=request.user)

    context['projet_mandats'] = projet_mandats
    context['mandats'] = mandats
    return render(request, 'md_registre/pages/list-mandat.html', context)


#==========================================================================
#================================CRUD PROJET MANDAT DE GESTION=============
@csrf_exempt
@login_required(login_url="accounts_login")
def add_mandat_reg(request):
    context = dict()
    form_info_princ = MandatForm(request.POST or None)
    form_autr_info = AutreInfosForm(request.POST or None)

    if (form_info_princ.is_valid() and form_autr_info.is_valid()):
        mandat = form_info_princ.save(commit=False)
        mandat.user = request.user
        mandat.is_mandat = True
        mandat.save()

        form_autr_info.instance.projet_mandat = mandat
        form_autr_info.save()
        messages.success(request, "Mandat enregistrer avec success")
        return redirect('index_reg')

    context['form_info_princ'] = form_info_princ
    context['form_autr_info'] = form_autr_info
    return render(request, 'md_registre/pages/add-mandat.html', context)


class MandatUpdateView(TemplateResponseMixin, LoginRequiredMixin, View):
    template_name = 'md_registre/pages/modif-mandat.html'
    mandat = None

    def get(self, request, pk, *args, **kwargs):
        try:
            self.mandat = FICHE_PROJET_MANDAT.objects.get(id=pk, user=request.user)
        except FICHE_PROJET_MANDAT.DoesNotExist:
            return render(request,'error-pages/404_page.html')

        form_info_princ = MandatForm(instance=self.mandat)

        form_autr_info = AutreInfosForm(instance=self.mandat.fiche_autre_infos)
        return self.render_to_response({
            'form_info_princ': form_info_princ,
            'form_autr_info': form_autr_info,
            'mandat': self.mandat,
        })
    
    def post(self, request, pk):
        try:
            self.mandat = FICHE_PROJET_MANDAT.objects.get(id=pk, user=request.user)
        except FICHE_PROJET_MANDAT.DoesNotExist:
            return render(request,'error-page/404_page.html')

        form_info_princ = MandatForm(
            instance=self.mandat, 
            data=request.POST)

        form_autr_info = AutreInfosForm(
            instance=self.mandat.fiche_autre_infos,
            data=request.POST)
        if form_info_princ.is_valid() and form_autr_info.is_valid():
            mandat = form_info_princ.save(commit=False)
            mandat.save()

            form_autr_info.instance.projet_mandat=mandat
            form_autr_info.save()
            messages.success(request, "Mandat modifier avec success")
            return redirect('index_reg')

        return self.render_to_response({
            'form_info_princ': form_info_princ,
            'form_autr_info': form_autr_info,
            'mandat': self.mandat,
        })



@csrf_exempt
@login_required(login_url="accounts_login")
def supprimer_mandat_reg(request, pk):
    return delete_mandat(request, pk,"Mandat supprimer avec success")



#==========================================================================
#================================CRUD PROJET MANDAT DE GESTION=============
@csrf_exempt
@login_required(login_url="accounts_login")
def add_proj_mandat_reg(request):
    context = dict()
    form_info_princ = ProjetMandatForm(request.POST or None)
    form_autr_info = AutreInfosForm(request.POST or None)

    if form_info_princ.is_valid() and form_autr_info.is_valid():
        proj_mandat = form_info_princ.save(commit=False)
        proj_mandat.user = request.user
        proj_mandat.save()

        form_autr_info.instance.projet_mandat = proj_mandat
        form_autr_info.save()

        messages.success(request, "Projet mandat enregistrer avec success")
        return redirect('index_reg')

    context['form_info_princ'] = form_info_princ
    context['form_autr_info'] = form_autr_info
    context['is_proj'] = True
    return render(request, 'md_registre/pages/add-mandat.html', context)


class ProjetMandatUpdateView(TemplateResponseMixin, LoginRequiredMixin, View):
    template_name = 'md_registre/pages/modif-mandat.html'
    proj_mandat = None

    def get(self, request, pk, *args, **kwargs):
        try:
            self.proj_mandat = FICHE_PROJET_MANDAT.objects.get(id=pk, user=request.user)
        except FICHE_PROJET_MANDAT.DoesNotExist:
            return render(request,'error-pages/404_page.html')

        form_info_princ = ProjetMandatForm(instance=self.proj_mandat)

        form_autr_info = AutreInfosForm(instance=self.proj_mandat.fiche_autre_infos)
        return self.render_to_response({
            'form_info_princ': form_info_princ,
            'form_autr_info': form_autr_info,
            'mandat': self.proj_mandat,
        })
    
    def post(self, request, pk):
        try:
            self.proj_mandat = FICHE_PROJET_MANDAT.objects.get(id=pk, user=request.user)
        except FICHE_PROJET_MANDAT.DoesNotExist:
            return render(request,'error-page/404_page.html')
        form_info_princ = MandatForm(
            instance=self.proj_mandat, 
            data=request.POST
        )

        form_autr_info = AutreInfosForm(
            instance=self.proj_mandat.fiche_autre_infos,
            data=request.POST
        )

        if form_info_princ.is_valid() and form_autr_info.is_valid():
            proj_mandat = form_info_princ.save(commit=False)
            proj_mandat.save()

            form_autr_info.instance.projet_mandat=proj_mandat
            form_autr_info.save()
            messages.success(request, "Projet de manda modifier avec success")
            return redirect('index_reg')

        return self.render_to_response({
            'form_info_princ': form_info_princ,
            'form_autr_info': form_autr_info,
            'mandat': self.proj_mandat,
        })



@csrf_exempt
@login_required(login_url="accounts_login")
def proj_supprimer_mandat_reg(request, pk):
    return delete_mandat(request,  pk, "Projet de mandat supprimer avec success")


@csrf_exempt
@login_required(login_url="accounts_login")
def transform_projet_mandat_en_mandat(request, projet_id):
    try:
        mandat = FICHE_PROJET_MANDAT.objects.get(id=projet_id, user=request.user)
        mandat.is_mandat = True
        mandat.save()
        messages.success(request, "Vous avez transformé votre project de mandat en mandat avec success")
        return redirect('index_reg')
    except FICHE_PROJET_MANDAT.DoesNotExist:
        return redirect('error-page/404_page.html')




@csrf_exempt
@login_required(login_url="accounts_login")
def get_adress_prorio(request):

    proprio_id = request.GET['proprio']

    try:
        proprio_id = int(proprio_id)
        proprio = FICHE_PROPRIETAIRE_locat.objects.get(id=proprio_id)
        return JsonResponse({"data": proprio.adress}, safe=False)   
    except FICHE_PROPRIETAIRE_locat.DoesNotExist and ValueError:
        return JsonResponse({"data": ""}, safe=False)  









