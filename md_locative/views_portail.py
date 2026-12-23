"""Portail externe (INV-16, côté personne invitée) et gestion des accès (côté agence). Aucune règle ici : `md_locative.portail`."""
from pathlib import Path

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.cache import add_never_cache_headers
from django.utils.text import slugify
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from audit.models import Action
from audit.services import record
from core.fichiers import reponse_telechargement
from core.http import forbidden
from core.machine import PermissionRefusee
from core.scope import fiches_de_l_agence
from identites.limitation import LIMITE_PORTAIL, limiter
from md_locative import portail
from md_locative.forms_portail import AccesExterneForm
from md_locative.models import AccesExterne, FICHE_CONTRAT_BAIL_locat

LOGIN = "accounts_login"
LIEN_PERIME = "Ce lien n'est plus valable. Demandez-en un nouveau à votre agence."


def _protegee(reponse):
    add_never_cache_headers(reponse)
    reponse["Referrer-Policy"] = "no-referrer"
    reponse["X-Robots-Tag"] = "noindex"
    return reponse


@limiter("portail", LIMITE_PORTAIL)
@require_GET
def portail_accueil(request, jeton):
    acces = portail.resoudre(jeton)
    if acces is None:
        return _protegee(forbidden(request, LIEN_PERIME))
    return _protegee(render(request, "md_locative/portail.html", {
        "acces": acces, "lots": portail.contenu(acces, timezone.localdate()), "documents": portail.documents_visibles(acces), "jeton": jeton}))


@limiter("portail", LIMITE_PORTAIL)
@require_GET
def portail_document(request, jeton, document_pk):
    document = portail.document_autorise(jeton, document_pk)       # relit l'accès à CHAQUE téléchargement
    if document is None:
        return _protegee(forbidden(request, LIEN_PERIME))
    if document.statut_controle != "valide":
        return _protegee(forbidden(request, LIEN_PERIME))
    try:
        fichier = document.fichier.open("rb")
    except (FileNotFoundError, ValueError) as erreur:
        raise Http404("Fichier introuvable") from erreur
    record(Action.TELECHARGEMENT_DOCUMENT, request=request, objet_type="document", objet_id=document.pk, details={"acces_externe": True})
    return _protegee(reponse_telechargement(fichier, document.fichier.name, f"{slugify(document.name) or 'document'}{Path(document.fichier.name).suffix.lower()}"))


def _lien_portail(request, jeton):
    return request.build_absolute_uri(reverse("portail_accueil", args=[jeton]))


@login_required(login_url=LOGIN)
@require_http_methods(["GET", "POST"])
def acces_du_bail(request, pk):
    bail = get_object_or_404(fiches_de_l_agence(FICHE_CONTRAT_BAIL_locat.objects.select_related("locataire", "proprietaire"), request.user), pk=pk)
    formulaire = AccesExterneForm(request.POST or None, user=request.user, bail=bail)
    lien = None
    if request.method == "POST" and formulaire.is_valid():
        try:
            emission = portail.emettre(request.user, bail_pks=[bail.pk], cle=formulaire.cleaned_data["cle"], **formulaire.parametres())
        except PermissionRefusee:
            return forbidden(request)
        except portail.AccesRefuse as refus:
            formulaire.add_error(None, str(refus))
        else:
            if emission.jeton:
                lien = _lien_portail(request, emission.jeton)
                messages.success(request, "Accès créé. Copiez le lien ci-dessous : il ne sera plus affiché.")
                formulaire = AccesExterneForm(user=request.user, bail=bail)
            else:
                messages.info(request, "Cet accès existait déjà : rien n'a été dupliqué.")
    return _page_acces(request, bail, formulaire, lien)


def _page_acces(request, bail, formulaire, lien=None):
    acces = AccesExterne.objects.filter(droits__bail=bail, organisation=bail.organisation).order_by("-cree_le")
    reponse = render(request, "md_locative/acces_bail.html", {"nav_actif": "baux", "bail": bail, "form": formulaire, "acces_liste": acces, "lien": lien,
                                                               "maintenant": timezone.now()})
    return _protegee(reponse) if lien else reponse


@login_required(login_url=LOGIN)
@require_POST
def revoquer_acces(request, pk):
    acces = fiches_de_l_agence(AccesExterne.objects.all(), request.user).filter(pk=pk).first()
    if acces is None:
        raise Http404
    try:
        if request.POST.get("action") == "renouveler":
            jeton = portail.renouveler_lien(request.user, pk)
            return _afficher_lien_renouvele(request, acces, _lien_portail(request, jeton))
        else:
            portail.revoquer(request.user, pk)
            messages.info(request, "Accès révoqué : le lien ne fonctionne plus.")
    except PermissionRefusee:
        return forbidden(request)
    except portail.AccesRefuse as refus:
        messages.error(request, str(refus))
    bail_id = acces.droits.values_list("bail_id", flat=True).first()
    if bail_id is None:        # accès sans aucun droit restant : pas de page de bail où revenir (SEC-04-F2, 500 avant)
        return redirect("liste_baux")
    return redirect("acces_du_bail", pk=bail_id)


def _afficher_lien_renouvele(request, acces, lien):
    """Le nouveau lien n'est jamais mis dans `messages` (stocké puis rendu sur une autre page) : réponse directe, en-têtes de protection."""
    bail = fiches_de_l_agence(FICHE_CONTRAT_BAIL_locat.objects.select_related("locataire", "proprietaire"), request.user).filter(
        pk=acces.droits.values_list("bail_id", flat=True).first()).first()
    if bail is None:
        raise Http404
    return _page_acces(request, bail, AccesExterneForm(user=request.user, bail=bail), lien)
