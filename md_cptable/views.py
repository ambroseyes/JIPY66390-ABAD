from django.contrib import messages
from django.shortcuts import render
from django.shortcuts import redirect
from django.views.generic.base import TemplateResponseMixin, View
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.decorators import login_required



from md_cptable.forms import (
    ClasseComptableForm, CompteComptableForm, 
    JournalComptableForm, OperationDiverseForm, 
    PaiementBancaireAPIForm, TypeComptableForm
)
from md_cptable.models import (
    FICHE_CLASSE_COMPTABLE, FICHE_COMPTE_COMPTABLE, 
    FICHE_JOURNAL_COMPTABLE, FICHE_PAIEMENT_CARTE_BANCAIRE, 
    FICHE_TYPE_COMPTABILITE, OPERATION_DIVERSE
)
from accounts.utility.request_context import request_context
from accounts.utility.confirm_delete import ConfirmDeleteMixin
from core.scope import utilisateurs_du_perimetre
from django.http import Http404



@login_required(login_url="accounts_login")
def index_md_comptable(request):
    context = {}
    return render(request, 'md_cptable/index.html', context)


#========================================================================================
#=======================CRUD CLASSE COMPTABLE============================================
#========================================================================================
class ListClasseComptable(TemplateResponseMixin, LoginRequiredMixin, View):
    context = request_context
    template_name = "md_cptable/pages/classe-compte/list-classe.html"

    def get(self, request, *args, **kwoargs):
        classe_cptables = FICHE_CLASSE_COMPTABLE.objects.filter(user__in=utilisateurs_du_perimetre(request.user))
        self.context['classe_cptables'] = classe_cptables
        return render(request, self.template_name, self.context)
    

class CreateClasseComptable(TemplateResponseMixin, LoginRequiredMixin, View):
    form = ClasseComptableForm
    context = request_context
    template_name = "md_cptable/pages/classe-compte/formulaire/add-classe.html"


    def get(self, request, *args, **kwoargs):

        self.context['form'] = self.form(user=request.user)
        return render(request, self.template_name, self.context)
    

    def post(self, request, *args, **kwoargs):
        form = self.form(request.POST, user=request.user)

        if form.is_valid():
            classe = form.save(commit=False)
            classe.user = request.user
            classe.save()
            messages.success(request, "Classe comptable ajouter avec success")
            return redirect("list_classe_comptable")

        self.context['form'] = form
        return render(request, self.template_name, self.context)


class UpdateClasseComptable(TemplateResponseMixin, LoginRequiredMixin, View):
    form = ClasseComptableForm
    context = request_context
    template_name = "md_cptable/pages/classe-compte/formulaire/update-classe.html"
    classe = None

    def get_model(self, request, classe_id):
        try:
            self.classe = FICHE_CLASSE_COMPTABLE.objects.get(
                id=classe_id,
                user__in=utilisateurs_du_perimetre(request.user)
            )
            return self.classe
        except FICHE_CLASSE_COMPTABLE.DoesNotExist:
            raise Http404 from None


    def get(self, request, classe_id, *args, **kwoargs):
        self.classe = self.get_model(request, classe_id)

        self.context['form'] = self.form(instance=self.classe, user=request.user)
        self.context['classe'] = self.classe
        return render(request, self.template_name, self.context)
    

    def post(self, request, classe_id, *args, **kwoargs):
        self.classe = self.get_model(request, classe_id)
        form = self.form(instance=self.classe, data=request.POST, user=request.user)

        if form.is_valid():
            form.save()
            messages.success(request, "Classe comptable modifier avec success")
            return redirect("list_classe_comptable")

        self.context['classe'] = self.classe

        self.context['form'] = form
        return render(request, self.template_name, self.context)


class DeleteClasseComptable(ConfirmDeleteMixin, TemplateResponseMixin, LoginRequiredMixin, View):
    # GET : confirmation sans écriture ; POST : suppression (ConfirmDeleteMixin).
    libelle = 'cette classe comptable'
    retour = 'list_classe_comptable'
    libelle_retour = 'Classes comptables'
    nav_actif = 'comptabilite'

    classe = None

    def get_model(self, request, classe_id):
        try:
            self.classe = FICHE_CLASSE_COMPTABLE.objects.get(
                id=classe_id,
                user__in=utilisateurs_du_perimetre(request.user)
            )
            return self.classe
        except FICHE_CLASSE_COMPTABLE.DoesNotExist:
            raise Http404 from None


    def post(self, request, classe_id, *args, **kwoargs):
        self.classe = self.get_model(request, classe_id)
        self.classe.delete()
        messages.error(request, "Classe comptable supprimer avec success")
        return redirect("list_classe_comptable")


#==========================================================================================
#=======================CRUD COMPTE COMPTABLE==============================================
#==========================================================================================
class ListCptComptable(TemplateResponseMixin, LoginRequiredMixin, View):
    context = request_context
    template_name = "md_cptable/pages/compte/list-compte.html"

    def get(self, request, *args, **kwoargs):
        cptables = FICHE_COMPTE_COMPTABLE.objects.filter(classe_comptable__user__in=utilisateurs_du_perimetre(request.user))
        self.context['cptables'] = cptables
        return render(request, self.template_name, self.context)


class CreateCptComptable(TemplateResponseMixin, LoginRequiredMixin, View):
    form = CompteComptableForm
    context = request_context
    template_name = "md_cptable/pages/compte/formulaire/add-cpt.html"


    def get(self, request, *args, **kwoargs):

        self.context['form'] = self.form(user=request.user)
        return render(request, self.template_name, self.context)
    

    def post(self, request, *args, **kwoargs):
        form = self.form(request.POST, user=request.user)

        if form.is_valid():
            form.save()
            messages.success(request, "Compte comptable ajouter avec success")
            return redirect("list_cpt_comptable")

        self.context['form'] = form
        return render(request, self.template_name, self.context)


class UpdateCptComptable(TemplateResponseMixin, LoginRequiredMixin, View):
    form = CompteComptableForm
    context = request_context
    template_name = "md_cptable/pages/compte/formulaire/update-cpt.html"
    cpt = None

    def get_model(self, request, cpt_id):
        try:
            self.cpt = FICHE_COMPTE_COMPTABLE.objects.get(
                id=cpt_id,
                classe_comptable__user__in=utilisateurs_du_perimetre(request.user)
            )
            return self.cpt
        except FICHE_COMPTE_COMPTABLE.DoesNotExist:
            raise Http404 from None


    def get(self, request, cpt_id, *args, **kwoargs):
        self.cpt = self.get_model(request, cpt_id)

        self.context['form'] = self.form(instance=self.cpt, user=request.user)
        self.context['cpt'] = self.cpt
        return render(request, self.template_name, self.context)
    

    def post(self, request, cpt_id, *args, **kwoargs):
        self.cpt = self.get_model(request, cpt_id)
        form = self.form(instance=self.cpt, data=request.POST, user=request.user)

        if form.is_valid():
            form.save()
            messages.success(request, "Compte comptable modifier avec success")
            return redirect("list_cpt_comptable")

        self.context['cpt'] = self.cpt

        self.context['form'] = form
        return render(request, self.template_name, self.context)


class DeleteCptComptable(ConfirmDeleteMixin, TemplateResponseMixin, LoginRequiredMixin, View):
    # GET : confirmation sans écriture ; POST : suppression (ConfirmDeleteMixin).
    libelle = 'ce compte comptable'
    retour = 'list_cpt_comptable'
    libelle_retour = 'Comptes comptables'
    nav_actif = 'comptabilite'

    cpt = None

    def get_model(self, request, cpt_id):
        try:
            self.cpt = FICHE_COMPTE_COMPTABLE.objects.get(
                id=cpt_id,
                classe_comptable__user__in=utilisateurs_du_perimetre(request.user)
            )
            return self.cpt
        except FICHE_COMPTE_COMPTABLE.DoesNotExist:
            raise Http404 from None


    def post(self, request, cpt_id, *args, **kwoargs):
        self.cpt = self.get_model(request, cpt_id)
        self.cpt.delete()
        messages.error(request, "Compte comptable supprimer avec success")
        return redirect("list_cpt_comptable")


#==========================================================================================
#=======================CRUD TYPE COMPTABILITE==============================================
#==========================================================================================
class ListTypeCptComptable(TemplateResponseMixin, LoginRequiredMixin, View):
    context = request_context
    template_name = "md_cptable/pages/type-comptable/list-typCpt.html"

    def get(self, request, *args, **kwoargs):
        typcptables = FICHE_TYPE_COMPTABILITE.objects.filter(user__in=utilisateurs_du_perimetre(request.user))
        self.context['typCptables'] = typcptables
        return render(request, self.template_name, self.context)


class CreateTypeCptComptable(TemplateResponseMixin, LoginRequiredMixin, View):
    form = TypeComptableForm
    context = request_context
    template_name = "md_cptable/pages/type-comptable/formulaire/add-typCpt.html"


    def get(self, request, *args, **kwargs):

        self.context['form'] = self.form(user=request.user)
        return render(request, self.template_name, self.context)
    

    def post(self, request, *args, **kwoargs):
        form = self.form(request.POST, user=request.user)

        if form.is_valid():
            type_cptable = form.save(commit=False)
            type_cptable.user = request.user
            type_cptable.save()

            messages.success(request, "Type de comptabilité ajouter avec success")
            return redirect("list_typCpt_comptable")

        self.context['form'] = form
        return render(request, self.template_name, self.context)


class UpdateTypeCptComptable(TemplateResponseMixin, LoginRequiredMixin, View):
    form = TypeComptableForm
    context = request_context
    template_name = "md_cptable/pages/type-comptable/formulaire/update-typCpt.html"
    typcpt = None

    def get_model(self, request, typcpt_id):
        try:
            self.typcpt = FICHE_TYPE_COMPTABILITE.objects.get(
                id=typcpt_id,
                user__in=utilisateurs_du_perimetre(request.user)
            )
            return self.typcpt
        except FICHE_TYPE_COMPTABILITE.DoesNotExist:
            raise Http404 from None


    def get(self, request, typcpt_id, *args, **kwoargs):
        self.typcpt = self.get_model(request, typcpt_id)

        self.context['form'] = self.form(instance=self.typcpt, user=request.user)
        self.context['typCpt'] = self.typcpt
        return render(request, self.template_name, self.context)
    

    def post(self, request, typcpt_id, *args, **kwargs):
        self.typcpt = self.get_model(request, typcpt_id)
        form = self.form(instance=self.typcpt, data=request.POST, user=request.user)

        if form.is_valid():
            form.save()
            messages.success(request, "Type comptabilité modifier avec success")
            return redirect("list_typCpt_comptable")

        self.context['typCpt'] = self.typcpt

        self.context['form'] = form
        return render(request, self.template_name, self.context)


class DeleteTypeCptComptable(ConfirmDeleteMixin, TemplateResponseMixin, LoginRequiredMixin, View):
    # GET : confirmation sans écriture ; POST : suppression (ConfirmDeleteMixin).
    libelle = 'ce type de comptabilité'
    retour = 'list_typCpt_comptable'
    libelle_retour = 'Types de comptabilité'
    nav_actif = 'comptabilite'

    typcpt = None

    def get_model(self, request, typcpt_id):
        try:
            self.typcpt = FICHE_TYPE_COMPTABILITE.objects.get(
                id=typcpt_id,
                user__in=utilisateurs_du_perimetre(request.user)
            )
            return self.typcpt
        except FICHE_TYPE_COMPTABILITE.DoesNotExist:
            raise Http404 from None


    def post(self, request, typcpt_id, *args, **kwoargs):
        self.typcpt = self.get_model(request, typcpt_id)
        self.typcpt.delete()
        messages.error(request, "Type comptabilité supprimer avec success")
        return redirect("list_typCpt_comptable")



#==========================================================================================
#=======================CRUD TYPE COMPTABILITE==============================================
#==========================================================================================
class ListJournalCptComptable(TemplateResponseMixin, LoginRequiredMixin, View):
    context = request_context
    template_name = "md_cptable/pages/journal/list-journal.html"

    def get(self, request, *args, **kwoargs):
        journals = FICHE_JOURNAL_COMPTABLE.objects.filter(user__in=utilisateurs_du_perimetre(request.user))
        self.context['journals'] = journals
        return render(request, self.template_name, self.context)


class CreateJournalCptComptable(TemplateResponseMixin, LoginRequiredMixin, View):
    form = JournalComptableForm
    context = request_context
    template_name = "md_cptable/pages/journal/formulaire/add-journal.html"


    def get(self, request, *args, **kwargs):

        self.context['form'] = self.form(user=request.user)
        return render(request, self.template_name, self.context)
    

    def post(self, request, *args, **kwoargs):
        form = self.form(request.POST, user=request.user)

        if form.is_valid():
            journal = form.save(commit=False)
            journal.user = request.user
            journal.save()

            messages.success(request, "Journal comptable ajouter avec success")
            return redirect("list_journalCpt_comptable")

        self.context['form'] = form
        return render(request, self.template_name, self.context)


class UpdateJournalCptComptable(TemplateResponseMixin, LoginRequiredMixin, View):
    form = JournalComptableForm
    context = request_context
    template_name = "md_cptable/pages/journal/formulaire/update-journal.html"
    journal = None

    def get_model(self, request, journal_id):
        try:
            self.journal = FICHE_JOURNAL_COMPTABLE.objects.get(
                id=journal_id,
                user__in=utilisateurs_du_perimetre(request.user)
            )
            return self.journal
        except FICHE_JOURNAL_COMPTABLE.DoesNotExist:
            raise Http404 from None


    def get(self, request, journal_id, *args, **kwoargs):
        self.journal = self.get_model(request, journal_id)

        self.context['form'] = self.form(instance=self.journal, user=request.user)
        self.context['journal'] = self.journal
        return render(request, self.template_name, self.context)
    

    def post(self, request, journal_id, *args, **kwargs):
        self.journal = self.get_model(request, journal_id)
        form = self.form(instance=self.journal, data=request.POST, user=request.user)

        if form.is_valid():
            form.save()
            messages.success(request, "Journal comptable modifier avec success")
            return redirect("list_journalCpt_comptable")

        self.context['journal'] = self.journal

        self.context['form'] = form
        return render(request, self.template_name, self.context)


class DeleteJournalCptComptable(ConfirmDeleteMixin, TemplateResponseMixin, LoginRequiredMixin, View):
    # GET : confirmation sans écriture ; POST : suppression (ConfirmDeleteMixin).
    libelle = 'ce journal comptable'
    retour = 'list_journalCpt_comptable'
    libelle_retour = 'Journaux comptables'
    nav_actif = 'comptabilite'

    journal = None

    def get_model(self, request, journal_id):
        try:
            self.journal = FICHE_JOURNAL_COMPTABLE.objects.get(
                id=journal_id,
                user__in=utilisateurs_du_perimetre(request.user)
            )
            return self.journal
        except FICHE_JOURNAL_COMPTABLE.DoesNotExist:
            raise Http404 from None


    def post(self, request, journal_id, *args, **kwoargs):
        self.journal = self.get_model(request, journal_id)
        self.journal.delete()
        messages.error(request, "Journal comptable supprimer avec success")
        return redirect("list_journalCpt_comptable")




#==========================================================================================
#=======================CRUD OD COMPTABILITE==============================================
#==========================================================================================
class ListOdComptable(TemplateResponseMixin, LoginRequiredMixin, View):
    context = request_context
    template_name = "md_cptable/pages/opero-diverse/list-od.html"

    def get(self, request, *args, **kwoargs):
        ods = OPERATION_DIVERSE.objects.filter(user__in=utilisateurs_du_perimetre(request.user))
        self.context['ods'] = ods
        return render(request, self.template_name, self.context)


class CreateOdComptable(TemplateResponseMixin, LoginRequiredMixin, View):
    form = OperationDiverseForm
    context = request_context
    template_name = "md_cptable/pages/opero-diverse/formulaire/add-od.html"


    def get(self, request, *args, **kwargs):

        self.context['form'] = self.form(user=request.user)
        return render(request, self.template_name, self.context)
    

    def post(self, request, *args, **kwoargs):
        form = self.form(request.POST, user=request.user)

        if form.is_valid():
            od = form.save(commit=False)
            od.user = request.user
            od.save()

            messages.success(request, "OD comptable ajouter avec success")
            return redirect("list_ODCpt_comptable")

        self.context['form'] = form
        return render(request, self.template_name, self.context)


class UpdateOdComptable(TemplateResponseMixin, LoginRequiredMixin, View):
    form = OperationDiverseForm
    context = request_context
    template_name = "md_cptable/pages/opero-diverse/formulaire/update-od.html"
    od = None

    def get_model(self, request, od_id):
        try:
            self.od = OPERATION_DIVERSE.objects.get(
                id=od_id,
                user__in=utilisateurs_du_perimetre(request.user)
            )
            return self.od
        except OPERATION_DIVERSE.DoesNotExist:
            raise Http404 from None


    def get(self, request, od_id, *args, **kwoargs):
        self.od = self.get_model(request, od_id)

        self.context['form'] = self.form(instance=self.od, user=request.user)
        self.context['od'] = self.od
        return render(request, self.template_name, self.context)
    

    def post(self, request, od_id, *args, **kwargs):
        self.od = self.get_model(request, od_id)
        form = self.form(instance=self.od, data=request.POST, user=request.user)

        if form.is_valid():
            form.save()
            messages.success(request, "OD comptable modifier avec success")
            return redirect("list_ODCpt_comptable")

        self.context['od'] = self.od

        self.context['form'] = form
        return render(request, self.template_name, self.context)


class DeleteOdCptComptable(ConfirmDeleteMixin, TemplateResponseMixin, LoginRequiredMixin, View):
    # GET : confirmation sans écriture ; POST : suppression (ConfirmDeleteMixin).
    libelle = 'cette opération diverse'
    retour = 'list_ODCpt_comptable'
    libelle_retour = 'Opérations diverses'
    nav_actif = 'comptabilite'

    od = None

    def get_model(self, request, od_id):
        try:
            self.od = OPERATION_DIVERSE.objects.get(
                id=od_id,
                user__in=utilisateurs_du_perimetre(request.user)
            )
            return self.od
        except OPERATION_DIVERSE.DoesNotExist:
            raise Http404 from None


    def post(self, request, od_id, *args, **kwoargs):
        self.od = self.get_model(request, od_id)
        self.od.delete()
        messages.error(request, "OD comptable supprimer avec success")
        return redirect("list_ODCpt_comptable")


#==========================================================================================
#=======================CRUD OD COMPTABILITE==============================================
#==========================================================================================
class ListAPIs(TemplateResponseMixin, LoginRequiredMixin, View):
    context = request_context
    template_name = "md_cptable/pages/api/list-api.html"

    def get(self, request, *args, **kwoargs):
        api_bancs = FICHE_PAIEMENT_CARTE_BANCAIRE.objects.filter(user__in=utilisateurs_du_perimetre(request.user))
        self.context['api_bancs'] = api_bancs
        return render(request, self.template_name, self.context)


class CreateAPIs(TemplateResponseMixin, LoginRequiredMixin, View):
    form = PaiementBancaireAPIForm
    context = request_context
    template_name = "md_cptable/pages/api/formulaire/add-api.html"


    def get(self, request, *args, **kwargs):

        self.context['form'] = self.form()
        return render(request, self.template_name, self.context)
    

    def post(self, request, *args, **kwoargs):
        form = self.form(request.POST)

        if form.is_valid():
            api = form.save(commit=False)
            api.user = request.user
            api.save()

            messages.success(request, "APIs bancaire ajouter avec success")
            return redirect("list_APIs")

        self.context['form'] = form
        return render(request, self.template_name, self.context)


class UpdateAPIs(TemplateResponseMixin, LoginRequiredMixin, View):
    form = PaiementBancaireAPIForm
    context = request_context
    template_name = "md_cptable/pages/api/formulaire/update-api.html"
    api = None

    def get_model(self, request, api_id):
        try:
            self.api = FICHE_PAIEMENT_CARTE_BANCAIRE.objects.get(
                id=api_id,
                user__in=utilisateurs_du_perimetre(request.user)
            )
            return self.api
        except FICHE_PAIEMENT_CARTE_BANCAIRE.DoesNotExist:
            raise Http404 from None


    def get(self, request, api_id, *args, **kwoargs):
        self.api = self.get_model(request, api_id)

        self.context['form'] = self.form(instance=self.api)
        self.context['api'] = self.api
        return render(request, self.template_name, self.context)
    

    def post(self, request, api_id, *args, **kwargs):
        self.api = self.get_model(request, api_id)
        form = self.form(
            instance=self.api, 
            data=request.POST
        )

        if form.is_valid():
            form.save()
            messages.success(request, "APIs BANCAIRE modifier avec success")
            return redirect("list_APIs")

        self.context['api'] = self.api

        self.context['form'] = form
        return render(request, self.template_name, self.context)


class DeleteAPIs(ConfirmDeleteMixin, TemplateResponseMixin, LoginRequiredMixin, View):
    # GET : confirmation sans écriture ; POST : suppression (ConfirmDeleteMixin).
    libelle = 'cette API bancaire'
    retour = 'list_APIs'
    libelle_retour = 'APIs bancaires'
    nav_actif = 'comptabilite'

    api = None

    def get_model(self, request, api_id):
        try:
            self.api = FICHE_PAIEMENT_CARTE_BANCAIRE.objects.get(
                id=api_id,
                user__in=utilisateurs_du_perimetre(request.user)
            )
            return self.api
        except FICHE_PAIEMENT_CARTE_BANCAIRE.DoesNotExist:
            raise Http404 from None


    def post(self, request, api_id, *args, **kwoargs):
        self.api = self.get_model(request, api_id)
        self.api.delete()
        messages.error(request, "APIs BANCAIRE supprimer avec success")
        return redirect("list_APIs")










































































































































































































































