import logging
import smtplib

from django.core.exceptions import ObjectDoesNotExist
from django.core.mail import BadHeaderError
from django.db import transaction
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.views.generic.base import TemplateResponseMixin, View
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib import messages
#from django.core.mail import send_mail
from templated_mail.mail import BaseEmailMessage


from md_extranet.forms import ExtranetForm

from md_extranet.models import FICHE_EXTRANET
from md_locative.models import FICHE_PROPRIETAIRE_locat
from accounts.utility.request_context import request_context
from accounts.utility.confirm_delete import ConfirmDeleteMixin
from core.scope import utilisateurs_du_perimetre
from django.http import Http404, HttpResponse
from core.pagination import paginer
from core.listes import ConfigurationListe, appliquer, lire_etat

logger = logging.getLogger(__name__)

NAV_EXTRANET = "proprietaires"
LISTE_EXTRANET = ConfigurationListe(
    colonnes={"enseigne": "nom_enseigne", "adresse": "adresse", "code_postal": "code_postal", "ville": "ville", "pays": "pays", "telephone": "tel"},
    recherche=("nom_enseigne", "adresse", "code_postal", "ville", "pays", "tel"))


def _enregistrer_avec_logo(enregistrer, form):
    """Écrit la fiche (et son logo sur le disque). Renvoie False, avec une erreur sur le formulaire, si le fichier n'a pas pu être écrit.

    Le fichier est écrit avant la ligne en base : en cas d'échec, rien n'est créé ni modifié. La cause (chemin, disque plein)
    reste dans les journaux, jamais à l'écran.
    """
    try:
        with transaction.atomic():  # point de sauvegarde : l'échec reste local, la requête peut encore répondre
            enregistrer()
    except OSError:
        logger.exception("extranet : écriture du logo impossible")
        form.add_error("image_logo", "Le logo n'a pas pu être enregistré : réessayez plus tard ou choisissez un autre fichier.")
        return False
    return True


@login_required(login_url="accounts_login")
def index_extranet(request):
    return render(request, "md_extranet/index.html", {"nav_actif": NAV_EXTRANET})


#========================================================================================
#=======================CRUD GED============================================
#========================================================================================
class ListExtranet(TemplateResponseMixin, LoginRequiredMixin, View):
    context = request_context
    template_name = "md_extranet/pages/extranet/list_extranet.html"

    def get(self, request, *args, **kwargs):
        etat = lire_etat(request, LISTE_EXTRANET)
        extranets = paginer(request, appliquer(FICHE_EXTRANET.objects.filter(user__in=utilisateurs_du_perimetre(request.user)), LISTE_EXTRANET, etat))
        self.context['etat_liste'] = etat
        self.context['nav_actif'] = NAV_EXTRANET
        self.context['extranets'] = extranets
        return render(request, self.template_name, self.context)



class CreateExtranet(TemplateResponseMixin, LoginRequiredMixin, View):
    form = ExtranetForm
    context = request_context
    template_name = "md_extranet/pages/extranet/formulaire/add_extranet.html"


    def get(self, request, *args, **kwargs):
        self.context['nav_actif'] = NAV_EXTRANET
        self.context['form'] = self.form(user=request.user)
        return render(request, self.template_name, self.context)


    def post(self, request, *args, **kwargs):
        form = self.form(request.POST, request.FILES, user=request.user)

        if form.is_valid():
            extranet = form.save(commit=False)
            extranet.user = request.user
            if _enregistrer_avec_logo(extranet.save, form):
                messages.success(request, "Extranet crée avec success")
                return redirect("list_extranet")

        self.context['nav_actif'] = NAV_EXTRANET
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
                user__in=utilisateurs_du_perimetre(request.user)
            )
            return self.extranet
        except FICHE_EXTRANET.DoesNotExist:
            raise Http404 from None


    def get(self, request, extra_id, *args, **kwargs):
        self.extranet = self.get_model(request, extra_id)

        self.context['nav_actif'] = NAV_EXTRANET
        self.context['form'] = self.form(instance=self.extranet, user=request.user)
        self.context['extranet'] = self.extranet
        return render(request, self.template_name, self.context)
    

    def post(self, request, extra_id, *args, **kwargs):
        self.extranet = self.get_model(request, extra_id)
        form = self.form(instance=self.extranet, data=request.POST, files=request.FILES, user=request.user)

        if form.is_valid():
            if _enregistrer_avec_logo(form.save, form):
                messages.success(request, "Extranet modifier avec success")
                return redirect("list_extranet")

        self.context['nav_actif'] = NAV_EXTRANET
        self.context['extranet'] = self.extranet

        self.context['form'] = form
        return render(request, self.template_name, self.context)


class DeleteExtranet(ConfirmDeleteMixin, TemplateResponseMixin, LoginRequiredMixin, View):
    # GET : confirmation sans écriture ; POST : suppression (ConfirmDeleteMixin).
    libelle = 'cet extranet'
    retour = 'list_extranet'
    libelle_retour = 'Extranets'
    nav_actif = 'proprietaires'
    annonce_cascade = True

    extranet = None

    def get_model(self, request, extra_id):
        try:
            self.extranet = FICHE_EXTRANET.objects.get(
                id=extra_id,
                user__in=utilisateurs_du_perimetre(request.user)
            )
            return self.extranet
        except FICHE_EXTRANET.DoesNotExist:
            raise Http404 from None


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
                id=user_id, user__in=utilisateurs_du_perimetre(request.user)
            )
            return self.user
        except FICHE_PROPRIETAIRE_locat.DoesNotExist:
            raise Http404 from None

    def get(self, request, *args, **kwargs):
        #self.extranet = FICHE_EXTRANET.objects.first()
        proprios = FICHE_PROPRIETAIRE_locat.objects.filter(extranet_infos__extranet__user__in=utilisateurs_du_perimetre(request.user))
        self.context['nav_actif'] = NAV_EXTRANET
        self.context['proprios'] = proprios
        return render(request, self.template_name, self.context)
    

    def post(self, request, user_id, *args, **kwargs):
        # Inscription désactivée (décision D5) : l'ancien code lisait des champs inexistants et prévoyait
        # d'envoyer un mot de passe par e-mail. À remplacer par un jeton d'activation avec MOD-08.
        self.get_model(request, user_id)  # un propriétaire d'un autre compte reste un 404
        return HttpResponse(
            "L'inscription à l'espace propriétaires est indisponible pour le moment.",
            status=410, content_type="text/plain; charset=utf-8",
        )


class DesinscriptionExtranet(TemplateResponseMixin, LoginRequiredMixin, View):
    context = request_context
    template_name = "md_extranet/pages/extranet/inscript_extranet.html"
    user = None

    def get_model(self, request, user_id):
        try:
            # Le propriétaire doit appartenir au compte connecté : jamais d'accès par le seul identifiant.
            self.user = FICHE_PROPRIETAIRE_locat.objects.get(
                id=user_id, user__in=utilisateurs_du_perimetre(request.user)
            )
            return self.user
        except FICHE_PROPRIETAIRE_locat.DoesNotExist:
            raise Http404 from None
    
    
    def post(self, request, user_id, *args, **kwargs):
        user = self.get_model(request, user_id)
        try:
            infos = user.extranet_infos
        except ObjectDoesNotExist:  # ce propriétaire ne s'est jamais inscrit : rien à désinscrire
            raise Http404 from None
        if not infos.iscription:
            messages.info(request, "Ce propriétaire est déjà désinscrit.")
            return redirect("inscription_extranet")
        infos.iscription = False
        infos.save()
        try:
            BaseEmailMessage(template_name='email/desinscrip_extra.html').send(to=[user.email])
        except (OSError, smtplib.SMTPException, BadHeaderError):
            logger.exception("e-mail de désinscription non envoyé (propriétaire %s)", user.pk)
            messages.warning(request, "Désinscription enregistrée, mais l'e-mail de confirmation n'a pas pu être envoyé.")
        else:
            messages.success(request, "Désinscription effectuée.")
        return redirect("inscription_extranet")




