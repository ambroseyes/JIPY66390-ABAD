from django.shortcuts import redirect, render
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse
from django.views.generic.base import TemplateResponseMixin, View
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import HttpResponse


from md_locative.models import FICHE_PROPRIETAIRE_locat
from md_reg.forms import AutreInfosForm, ProjetMandatForm, MandatForm
from md_reg.models import FICHE_PROJET_MANDAT
from md_reg.utility.functions import delete_mandat
from accounts.utility.request_context import request_context


@csrf_exempt
@login_required(login_url="accounts_login")
def index_md_reg(request):
    context = {}
    projet_mandats = FICHE_PROJET_MANDAT.objects.filter(is_mandat=False, user=request.user)
    mandats = FICHE_PROJET_MANDAT.objects.filter(is_mandat=True, user=request.user)

    context['projet_mandats'] = projet_mandats
    context['mandats'] = mandats
    context['activated'] = 'index-md-reg'
    return render(request, 'md_registre/index.html', context)


#==========================================================================
#================================CRUD MANDAT DE GESTION=============
@csrf_exempt
@login_required(login_url="accounts_login")
def index_md_reg_mandats(request):
    context = {}
    context['activated'] = 'index-mandat'
    return render(request, 'md_registre/pages/registres/index-mandat.html', context)


@csrf_exempt
@login_required(login_url="accounts_login")
def liste_mandat(request):
    return render(request, 'md_registre/pages/registres/liste-mandat.html', {
        'mandats': FICHE_PROJET_MANDAT.objects.filter(is_mandat=True, user=request.user),
        'activated':'index-mandat'
    })


@csrf_exempt
@login_required(login_url="accounts_login")
def add_mandat_reg(request):
    context = {}
    form_info_princ = MandatForm(request.POST or None)
    form_autr_info = AutreInfosForm(request.POST or None)

    if (form_info_princ.is_valid() and form_autr_info.is_valid()):
        mandat = form_info_princ.save(commit=False)
        mandat.user = request.user
        mandat.adress_mandat = mandat.proprio_mandat.adress
        mandat.is_mandat = True
        mandat.save()

        form_autr_info.instance.projet_mandat = mandat
        form_autr_info.save()
        messages.success(request, "Mandat enregistrer avec success")
        return HttpResponse(status=204, headers={
            'HX-Trigger':'pojetMandatListChanged'
        })

    context['form_info_princ'] = form_info_princ
    context['form_autr_info'] = form_autr_info
    return render(
        request, 
        'md_registre/pages/registres/formulaires/mandat/form-mandat.html', 
        context
    )


class MandatUpdateView(TemplateResponseMixin, LoginRequiredMixin, View):
    template_name = 'md_registre/pages/registres/formulaires/mandat/form-mandat.html'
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
            return HttpResponse(status=204, headers={
                'HX-Trigger':'pojetMandatListChanged'
            })

        return self.render_to_response({
            'form_info_princ': form_info_princ,
            'form_autr_info': form_autr_info,
            'mandat': self.mandat,
        })



@csrf_exempt
@login_required(login_url="accounts_login")
def supprimer_mandat_reg(request, pk):
    return delete_mandat(request, pk,"Mandat supprimer avec success")

class DeleteMandatView(TemplateResponseMixin, LoginRequiredMixin, View):
    template_name = 'md_registre/pages/registres/formulaires/mandat/form-mandat.html'
    mandat = None

    def get(self, request, pk, *args, **kwargs):
        try:
            mandat = FICHE_PROJET_MANDAT.objects.get(id=pk, user=request.user)
            return render(
                request, 
                "md_registre/pages/registres/modals/delete.html",{
                    'mandat': mandat
                }
            )
        except FICHE_PROJET_MANDAT.DoesNotExist:
            return redirect('error-page/404_page.html')
    
    def post(self, request, pk):
        try:
            mandat = FICHE_PROJET_MANDAT.objects.get(id=pk, user=request.user)
            mandat.delete()
            messages.error(request, "Mandat supprimer avec success")
            return HttpResponse(status=204, headers={
                'HX-Trigger':'pojetMandatListChanged'
            })
        except FICHE_PROJET_MANDAT.DoesNotExist:
            return redirect('error-page/404_page.html') 
            


#==========================================================================
#================================CRUD PROJET MANDAT DE GESTION=============
@csrf_exempt
@login_required(login_url="accounts_login")
def liste_projet_mandat(request):
    return render(request, 'md_registre/pages/registres/liste-projet-mandat.html', {
        'projet_mandats': FICHE_PROJET_MANDAT.objects.filter(is_mandat=False, user=request.user),
        'activated':'index-projet'
    })


@csrf_exempt
@login_required(login_url="accounts_login")
def index_md_reg_projet_mandats(request):
    context = {}
    #context['projet_mandats'] = FICHE_PROJET_MANDAT.objects.filter(is_mandat=False, user=request.user)
    context['activated'] = 'index-projet'
    return render(request, 'md_registre/pages/registres/index-projet-mandat.html', context)


@csrf_exempt
@login_required(login_url="accounts_login")
def add_proj_mandat_reg(request):
    context = {}
    form_info_princ = ProjetMandatForm(request.POST or None)
    form_autr_info = AutreInfosForm(request.POST or None)

    if form_info_princ.is_valid() and form_autr_info.is_valid():
        proj_mandat = form_info_princ.save(commit=False)
        proj_mandat.user = request.user
        proj_mandat.adress_mandat = proj_mandat.proprio_mandat.adress
        proj_mandat.save()

        form_autr_info.instance.projet_mandat = proj_mandat
        form_autr_info.save()

        messages.success(request, "Projet mandat enregistrer avec success")
        return HttpResponse(status=204, headers={
            'HX-Trigger':'pojetMandatListChanged'
        })

    context['form_info_princ'] = form_info_princ
    context['form_autr_info'] = form_autr_info
    context['is_proj'] = True
    context['activated'] = 'index-projet'

    return render(
        request, 
        'md_registre/pages/registres/formulaires/projet-mandat/form-projet-mandat.html', 
        context
    )


class ProjetMandatUpdateView(TemplateResponseMixin, LoginRequiredMixin, View):
    template_name = 'md_registre/pages/registres/formulaires/projet-mandat/form-projet-mandat.html'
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
            return HttpResponse(status=204, headers={
                'HX-Trigger':'pojetMandatListChanged'
            })

        return self.render_to_response({
            'form_info_princ': form_info_princ,
            'form_autr_info': form_autr_info,
            'mandat': self.proj_mandat,
        })


class DeleteProjetMandatView(TemplateResponseMixin, LoginRequiredMixin, View):

    def get(self, request, pk, *args, **kwargs):
        try:
            projet = FICHE_PROJET_MANDAT.objects.get(id=pk, user=request.user)
            return render(
                request, 
                "md_registre/pages/registres/modals/delete.html",{
                    'projet': projet
                }
            )
        except FICHE_PROJET_MANDAT.DoesNotExist:
            return redirect('error-page/404_page.html')
    
    def post(self, request, pk):
        try:
            projet = FICHE_PROJET_MANDAT.objects.get(id=pk, user=request.user)
            projet.delete()
            messages.error(request, "Projet de mandat supprimer avec success")
            return HttpResponse(status=204, headers={
                'HX-Trigger':'pojetMandatListChanged'
            })
        except FICHE_PROJET_MANDAT.DoesNotExist:
            return redirect('error-page/404_page.html') 
            

class TransformProjetMandatView(TemplateResponseMixin, LoginRequiredMixin, View):

    def get(self, request, pk, *args, **kwargs):
        try:
            projet = FICHE_PROJET_MANDAT.objects.get(id=pk, user=request.user)
            return render(
                request, 
                "md_registre/pages/registres/modals/transform.html",{
                    'projet': projet
                }
            )
        except FICHE_PROJET_MANDAT.DoesNotExist:
            return redirect('error-page/404_page.html')
    
    def post(self, request, pk):
        try:
            mandat = FICHE_PROJET_MANDAT.objects.get(id=pk, user=request.user)
            mandat.is_mandat = True
            mandat.save()
            messages.success(request, "Vous avez transformé votre project de mandat en mandat avec success")
            return HttpResponse(status=204, headers={
                'HX-Trigger':'pojetMandatListChanged'
            })
        except FICHE_PROJET_MANDAT.DoesNotExist:
            return redirect('error-page/404_page.html')
            



@csrf_exempt
@login_required(login_url="accounts_login")
def get_adress_prorio(request):
    proprio_id = request.GET['proprio_mandat']
    try:
        proprio_id = int(proprio_id)
        proprio = FICHE_PROPRIETAIRE_locat.objects.get(id=proprio_id)
        return HttpResponse(proprio.adress)   
    except FICHE_PROPRIETAIRE_locat.DoesNotExist and ValueError:
        return HttpResponse("") 









