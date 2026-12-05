from django.db.models import Count, Min, Q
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
from django.utils import timezone
from core.pagination import paginer
from core.listes import ConfigurationListe, appliquer, lire_etat


STATUT_REGLEE, STATUT_EN_RETARD, STATUT_A_VENIR = "Réglée", "En retard", "À venir"


NAV_PRETS = "prets"
LISTE_PRETS = ConfigurationListe(
    colonnes={"code": "code", "designation": "designation", "proprietaire": "proprio__name", "montant": "montant", "reglees": "nb_reglees", "prochaine": "prochaine"},
    recherche=("code", "designation", "proprio__name"), ordre_par_defaut=("code", "pk"))

def _prets_de_l_agence(request):
    return FICHE_PRET_IMMOBILIER.objects.filter(user__in=utilisateurs_du_perimetre(request.user))


def statut_de_l_echeance(echeance, aujourd_hui):
    if echeance.is_regle:
        return STATUT_REGLEE
    return STATUT_EN_RETARD if echeance.date_echeance < aujourd_hui else STATUT_A_VENIR


@login_required(login_url="accounts_login")
def list_prets(request):
    """Les prêts de l'agence, avec l'avancement de leur échéancier, en une seule requête (pas une par prêt)."""
    aujourd_hui = timezone.localdate()
    impayee = Q(echeances__is_regle=False)
    prets = (_prets_de_l_agence(request).select_related("proprio")
             .annotate(nb_echeances=Count("echeances"),
                       nb_reglees=Count("echeances", filter=Q(echeances__is_regle=True)),
                       nb_en_retard=Count("echeances", filter=impayee & Q(echeances__date_echeance__lt=aujourd_hui)),
                       prochaine=Min("echeances__date_echeance", filter=impayee))
             )
    etat = lire_etat(request, LISTE_PRETS)
    return render(request, "md_finance/pages/prets/liste.html", {
        "nav_actif": "prets", "prets": paginer(request, appliquer(prets, LISTE_PRETS, etat)), "etat_liste": etat})


@login_required(login_url="accounts_login")
def list_echeances(request, pret_id):
    """L'échéancier d'un prêt de l'agence (404 pour le prêt d'une autre agence)."""
    pret = get_object_or_404(_prets_de_l_agence(request), pk=pret_id)
    aujourd_hui = timezone.localdate()
    lignes = [{"echeance": e, "statut": statut_de_l_echeance(e, aujourd_hui)}
              for e in pret.echeances.order_by("numero_echeance")]
    return render(request, "md_finance/pages/prets/echeances.html", {"nav_actif": "prets", "pret": pret, "lignes": lignes})


@login_required(login_url="accounts_login")
def index_md_finance(request):
    """Simulation d'un prêt, soumise en GET : le calcul ne lit ni n'écrit rien (ouvert à tout membre, y compris en lecture seule)."""
    parametres = request.GET if any(nom in request.GET for nom in CalculPretForm.base_fields) else None
    form = CalculPretForm(parametres)
    simulation = form.simulation if parametres is not None and form.is_valid() else None
    return render(request, 'md_finance/pages/index.html', {'form': form, 'simulation': simulation, 'nav_actif': NAV_PRETS})

class CreatePretImmo(TemplateResponseMixin, LoginRequiredMixin, View):
    form_pret = PretImmoForm
    template_name = "md_finance/pages/formulaire/pret-imo/add_pret.html"
    context = request_context
    def get(self, request, *args, **kwargs):
        self.context['form_pret'] = self.form_pret(user=request.user)
        
        self.context['nav_actif'] = NAV_PRETS
        return render(request, self.template_name, self.context)


    def post(self, request, *args, **kwargs):
        form_pret = self.form_pret(request.POST, user=request.user)

        if form_pret.is_valid():
            pret = form_pret.save(commit=False)
            pret.user = request.user
            pret.save()

            messages.success(request, "Pret ajouter avec success")
            return redirect('list_prets')

        self.context['form_pret'] = form_pret
        self.context['nav_actif'] = NAV_PRETS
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
            raise Http404 from None


    def get(self, request, pret_id, *args, **kwargs):
        self.pret = self.get_model(request, pret_id)
        self.context['form_pret'] = self.form_pret(instance=self.pret, user=request.user)
        self.context['pret'] = self.pret
        
        self.context['nav_actif'] = NAV_PRETS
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
        self.context['nav_actif'] = NAV_PRETS
        return render(request, self.template_name, self.context)


class DeletePretImmo(ConfirmDeleteMixin, TemplateResponseMixin, LoginRequiredMixin, View):
    # GET : confirmation sans écriture ; POST : suppression (ConfirmDeleteMixin).
    libelle = 'ce prêt'
    retour = 'list_prets'
    libelle_retour = 'Prêts'
    nav_actif = 'prets'
    annonce_cascade = True

    pret = None

    def get_model(self, request, pret_id):
        try:
            self.pret = FICHE_PRET_IMMOBILIER.objects.get(
                id=pret_id,
                user__in=utilisateurs_du_perimetre(request.user)
            )
            return self.pret
        except FICHE_PRET_IMMOBILIER.DoesNotExist:
            raise Http404 from None


    def post(self, request, pret_id, *args, **kwargs):
        self.pret = self.get_model(request, pret_id)
        self.pret.delete()
        messages.error(request, "Pret supprimer avec success")
        return redirect('list_prets')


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
            raise Http404 from None


    def get(self, request, pret_id, *args, **kwargs):
        self.pret = self.get_model(request, pret_id)
        self.context['form_echeance'] = self.form_echeance(pret=self.pret)
        self.context['pret'] = self.pret
        
        self.context['nav_actif'] = NAV_PRETS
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
        self.context['nav_actif'] = NAV_PRETS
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
            raise Http404 from None


    def get(self, request, echean_id, *args, **kwargs):
        self.echeance = self.get_model(request, echean_id)

        self.context['form_echeance'] = self.form_echeance(instance=self.echeance, user=request.user)
        self.context['echeance'] = self.echeance
        
        self.context['nav_actif'] = NAV_PRETS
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
        self.context['nav_actif'] = NAV_PRETS
        return render(request, self.template_name, self.context)



class DeleteEcheancePretImmo(ConfirmDeleteMixin, TemplateResponseMixin, LoginRequiredMixin, View):
    # GET : confirmation sans écriture ; POST : suppression (ConfirmDeleteMixin).
    libelle = 'cette échéance'
    retour = 'list_prets'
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
            raise Http404 from None


    def post(self, request, echean_id, *args, **kwargs):
        self.echeance = self.get_model(request, echean_id)
        pret_id = self.echeance.pret_immo_id  # relevé avant la suppression : l'objet n'a plus d'identifiant après
        self.echeance.delete()
        messages.error(request, "Écheance supprimer avec success")
        return redirect('list_echeances', pret_id)












