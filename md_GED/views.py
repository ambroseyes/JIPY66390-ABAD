from unicodedata import name
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.views.decorators.csrf import csrf_exempt
from django.views.generic.base import TemplateResponseMixin, View
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib import messages
from django.utils.text import slugify


from md_GED.forms import ClasseGDForm, DocumentGDForm
from md_GED.models import FICHE_CLASSEUR, FICHE_DOCUMENT
from accounts.utility.request_context import request_context
from django.http import Http404


@csrf_exempt
@login_required(login_url="accounts_login")
def index_GED(request):
    return render(request, "md_GD/index.html")



#========================================================================================
#=======================CRUD GED============================================
#========================================================================================
class ListClasseGD(TemplateResponseMixin, LoginRequiredMixin, View):
    context = request_context
    template_name = "md_GD/pages/classe_GD/list_classe_GD.html"

    def get(self, request, *args, **kwoargs):
        classes_GD = FICHE_CLASSEUR.objects.filter(user=request.user)
        self.context['classes_GD'] = classes_GD
        return render(request, self.template_name, self.context)



class CreateClasseGD(TemplateResponseMixin, LoginRequiredMixin, View):
    form = ClasseGDForm
    context = request_context
    template_name = "md_GD/pages/classe_GD/formulaire/add_classe_GD.html"


    def get(self, request, *args, **kwoargs):
        self.context['form'] = self.form()
        return render(request, self.template_name, self.context)


    def post(self, request, *args, **kwoargs):
        form = self.form(request.POST)

        if form.is_valid():
            classeGD = form.save(commit=False)
            classeGD.user = request.user
            classeGD.save()

            messages.success(request, "Classe GD ajouter avec success")
            return redirect("list_classGD")

        self.context['form'] = form
        return render(request, self.template_name, self.context)


class UpdateClasseGD(TemplateResponseMixin, LoginRequiredMixin, View):
    form = ClasseGDForm
    context = request_context
    template_name = "md_GD/pages/classe_GD/formulaire/update_classe_GD.html"
    classe_GED = None

    def get_model(self, request, GED_id):
        try:
            self.classe_GED = FICHE_CLASSEUR.objects.get(
                id=GED_id,
                user=request.user
            )
            return self.classe_GED
        except FICHE_CLASSEUR.DoesNotExist:
            raise Http404


    def get(self, request, GED_id, *args, **kwoargs):
        self.classe_GED = self.get_model(request, GED_id)

        self.context['form'] = self.form(instance=self.classe_GED)
        self.context['classe_GED'] = self.classe_GED
        return render(request, self.template_name, self.context)
    

    def post(self, request, GED_id, *args, **kwoargs):
        self.classe_GED = self.get_model(request, GED_id)
        form = self.form(
            instance=self.classe_GED, 
            data=request.POST
        )

        if form.is_valid():
            form.save()
            messages.success(request, "Classe GED modifier avec success")
            return redirect("list_classGD")

        self.context['form'] = form
        return render(request, self.template_name, self.context)


class DeleteClasseGD(TemplateResponseMixin, LoginRequiredMixin, View):

    classe_GED = None

    def get_model(self, request, GED_id):
        try:
            self.classe_GED = FICHE_CLASSEUR.objects.get(
                id=GED_id,
                user=request.user
            )
            return self.classe_GED
        except FICHE_CLASSEUR.DoesNotExist:
            raise Http404


    def get(self, request, GED_id, *args, **kwoargs):
        self.classe_GED = self.get_model(request, GED_id)
        self.classe_GED.delete()
        messages.error(request, "Classe GED supprimer avec success")
        return redirect("list_classGD")


#========================================================================================
#=======================CRUD DOCUMENTS ============================================
#========================================================================================
class ListDocGD(TemplateResponseMixin, LoginRequiredMixin, View):
    context = request_context
    template_name = "md_GD/pages/doc_GD/list_doc_GD.html"

    def get(self, request, *args, **kwoargs):
        docs_GD = FICHE_DOCUMENT.objects.filter(user=request.user)
        self.context['docs_GD'] = docs_GD
        return render(request, self.template_name, self.context)


class CreateDocGD(TemplateResponseMixin, LoginRequiredMixin, View):
    form = DocumentGDForm
    context = request_context
    template_name = "md_GD/pages/doc_GD/formulaire/add_doc_GD.html"


    def get(self, request, *args, **kwoargs):
        self.context['form'] = self.form(user=request.user)
        return render(request, self.template_name, self.context)


    def post(self, request, *args, **kwoargs):
        form = self.form(request.POST, request.FILES, user=request.user)

        if form.is_valid():
            doc = form.save(commit=False)
            doc.user = request.user
            tab = doc.fichier.url.split('.')
            if len(tab) > 1:
                ext = tab[-1]
                doc.fichier.name = f"{slugify(doc.name)}.{ext}"
            else:
                doc.fichier.name = f"{slugify(doc.name)}"
            doc.save()

            messages.success(request, "Document GD ajouter avec success")
            return redirect("list_docGD")

        self.context['form'] = form
        return render(request, self.template_name, self.context)


class UpdateDocGD(TemplateResponseMixin, LoginRequiredMixin, View):
    form = DocumentGDForm
    context = request_context
    template_name = "md_GD/pages/doc_GD/formulaire/update_doc_GD.html"
    doc_GED = None

    def get_model(self, request, doc_id):
        try:
            self.doc_GED = FICHE_DOCUMENT.objects.get(
                id=doc_id,
                user=request.user
            )
            return self.doc_GED
        except FICHE_DOCUMENT.DoesNotExist:
            raise Http404


    def get(self, request, doc_id, *args, **kwoargs):
        self.doc_GED = self.get_model(request, doc_id)

        self.context['form'] = self.form(instance=self.doc_GED, user=request.user)
        self.context['doc_GED'] = self.doc_GED
        return render(request, self.template_name, self.context)
    

    def post(self, request, doc_id, *args, **kwoargs):
        self.doc_GED = self.get_model(request, doc_id)
        form = self.form(
            instance=self.doc_GED,
            data=request.POST, 
            files=request.FILES,
            user=request.user
        )

        if form.is_valid():
            doc = form.save(commit=False)
            ext = doc.fichier.url.split('.')[-1]
            doc.fichier.name = f"{slugify(doc.name)}.{ext}"
            doc.save()
            messages.success(request, "Document GED modifier avec success")
            return redirect("list_docGD")

        self.context['form'] = form
        return render(request, self.template_name, self.context)


class DeleteDocGD(TemplateResponseMixin, LoginRequiredMixin, View):

    doc_GED = None

    def get_model(self, request, doc_id):
        try:
            self.doc_GED = FICHE_DOCUMENT.objects.get(
                id=doc_id,
                user=request.user
            )
            return self.doc_GED
        except FICHE_DOCUMENT.DoesNotExist:
            raise Http404


    def get(self, request, doc_id, *args, **kwoargs):
        self.doc_GED = self.get_model(request, doc_id)
        self.doc_GED.fichier.close()
        self.doc_GED.fichier.delete()
        self.doc_GED.delete()
        
        messages.error(request, "Document GED supprimer avec success")
        return redirect("list_docGD")

















