"""Biens et types de bail de l'agence (B) : liste, création, modification, suppression. Une agence ne voit et ne touche que les siens ; un identifiant étranger est un 404.

Même gabarit pour les deux référentiels (`Referentiel`) : seuls le modèle, les noms de routes et les libellés changent. La suppression est refusée tant qu'une fiche cite l'élément.
"""
import logging
from dataclasses import dataclass

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import IntegrityError, transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View
from django.views.decorators.http import require_http_methods

from accounts.utility.confirm_delete import ConfirmDeleteMixin
from core.pagination import paginer
from core.pannes import sans_panne_de_base
from core.services import organisation_de
from md_locative.forms import BienForm, LieuForm, TypeBailForm
from md_locative.models import FICHE_BIEN_LOCATIVE_locat, FICHE_LOCATION_locat, TYPE_BAIL
from md_travaux.forms import TypeTravauxForm
from md_travaux.models import FICHE_TYPE_TRAVAUX

LOGIN = "accounts_login"
sans_panne = sans_panne_de_base(logging.getLogger(__name__))


@dataclass(frozen=True)
class Referentiel:
    modele: type
    formulaire: type
    nav: str
    singulier: str          # « bien »
    pluriel: str            # « Biens »
    article: str            # « ce bien »
    liste: str
    ajout: str
    modification: str
    suppression: str
    doublon: str
    champ: str = "designation"      # colonne du libellé : `designation`, ou `name` pour les lieux
    icone: str = ""                 # identifiant du catalogue d'icônes (titre de page et état vide) ; vide : pas d'icône
    fiche: str = ""                 # route de la fiche détaillée d'un élément (biens : fiche à 360°) ; vide : aucune

    def de_l_agence(self, user):
        organisation = organisation_de(user)
        if organisation is None:
            return self.modele.objects.none()
        return self.modele.objects.filter(organisation=organisation).order_by(self.champ, "pk")


BIEN = Referentiel(FICHE_BIEN_LOCATIVE_locat, BienForm, "biens", "bien", "Biens", "ce bien", "liste_biens", "add_bien", "modifier_bien",
                   "supprimer_bien", "Un bien de votre agence porte déjà cette désignation.", icone="maison", fiche="graphe_bien")
TYPE_DE_BAIL = Referentiel(TYPE_BAIL, TypeBailForm, "types_bail", "type de bail", "Types de bail", "ce type de bail", "liste_types_bail", "add_type_bail",
                           "modifier_type_bail", "supprimer_type_bail", "Un type de bail de votre agence porte déjà cette désignation.", icone="reglages")


def types_de_fiches_citant(element):
    """Libellés des types de fiches qui citent encore cet élément. Vérifié AVANT de supprimer : certaines relations sont en CASCADE (prêts, états des lieux),
    donc supprimer un bien emporterait des fiches ; on ne s'en remet pas à PROTECT."""
    return [relation.related_model._meta.verbose_name_plural
            for relation in element._meta.related_objects
            if relation.related_model._base_manager.filter(**{relation.field.name: element}).exists()]


def _liste(request, ref):
    return render(request, "md_locative/referentiel_liste.html", {"nav_actif": ref.nav, "ref": ref, "elements": paginer(request, ref.de_l_agence(request.user))})


def _formulaire(request, ref, element):
    form = ref.formulaire(request.POST or None, instance=element, user=request.user)
    if request.method == "POST" and form.is_valid():
        enregistre = form.save(commit=False)
        if element is None:
            organisation = organisation_de(request.user)                  # l'agence ACTIVE de l'auteur ; jamais une valeur saisie
            if organisation is None:
                messages.error(request, "Votre compte n'appartient à aucune agence : rien n'a été enregistré.")
                return redirect(ref.liste)
            enregistre.organisation = organisation
        try:
            with transaction.atomic():
                enregistre.save()
        except IntegrityError:
            form.add_error(ref.champ, ref.doublon)                      # course entre deux envois : la contrainte de la base a refusé le doublon
        else:
            messages.success(request, f"{ref.singulier.capitalize()} {'modifié' if element else 'enregistré'}.")
            return redirect(ref.liste)
    return render(request, "md_locative/referentiel_form.html", {"nav_actif": ref.nav, "ref": ref, "form": form, "element": element})


def _suppression(ref):
    class Suppression(ConfirmDeleteMixin, LoginRequiredMixin, View):
        libelle = ref.article
        retour = ref.liste
        libelle_retour = ref.pluriel
        nav_actif = ref.nav

        def extra_details(self, objet):
            citations = types_de_fiches_citant(objet)
            return [("Cité par (suppression impossible)", ", ".join(map(str, citations)))] if citations else []

        def get_model(self, request, pk):
            try:
                return ref.de_l_agence(request.user).get(pk=pk)
            except ref.modele.DoesNotExist:
                raise Http404 from None

        def post(self, request, pk, *args, **kwargs):
            with transaction.atomic():
                element = self.get_model(request, pk)
                ref.modele.objects.select_for_update().filter(pk=element.pk).first()       # verrou de ligne : une fiche créée entre le contrôle et la suppression attend
                citations = types_de_fiches_citant(element)
                if citations:
                    messages.error(request, f"Suppression impossible : {ref.article} est cité par : {', '.join(map(str, citations))}.")
                    return redirect(ref.liste)
                element.delete()
            messages.success(request, f"{ref.singulier.capitalize()} supprimé.")
            return redirect(ref.liste)

    return sans_panne(Suppression.as_view())


def _vues(ref):
    @sans_panne
    @login_required(login_url=LOGIN)
    def liste(request):
        return _liste(request, ref)

    @sans_panne
    @login_required(login_url=LOGIN)
    @require_http_methods(["GET", "POST"])
    def ajouter(request):
        return _formulaire(request, ref, None)

    @sans_panne
    @login_required(login_url=LOGIN)
    @require_http_methods(["GET", "POST"])
    def modifier(request, pk):
        return _formulaire(request, ref, get_object_or_404(ref.de_l_agence(request.user), pk=pk))

    return liste, ajouter, modifier, _suppression(ref)


LIEU = Referentiel(FICHE_LOCATION_locat, LieuForm, "lieux", "lieu", "Lieux", "ce lieu", "liste_lieux", "add_lieu", "modifier_lieu", "supprimer_lieu",
                   "Un lieu de votre agence porte déjà ce nom.", champ="name", icone="carte")
TYPE_DE_TRAVAUX = Referentiel(FICHE_TYPE_TRAVAUX, TypeTravauxForm, "types_travaux", "type de travaux", "Types de travaux", "ce type de travaux", "liste_types_travaux",
                              "add_type_travaux", "modifier_type_travaux", "supprimer_type_travaux", "Un type de travaux de votre agence porte déjà cette désignation.", icone="types-travaux")


liste_biens, add_bien, modifier_bien, SupprimerBien = _vues(BIEN)
liste_types_bail, add_type_bail, modifier_type_bail, SupprimerTypeBail = _vues(TYPE_DE_BAIL)
liste_lieux, add_lieu, modifier_lieu, SupprimerLieu = _vues(LIEU)
liste_types_travaux, add_type_travaux, modifier_type_travaux, SupprimerTypeTravaux = _vues(TYPE_DE_TRAVAUX)
